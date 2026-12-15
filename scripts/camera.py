"""Blender entry for a non-destructive, editable first camera pass on a user's own animated scene."""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import frames, local, read, require

# Lens in mm, then start/end angle, elevation, and visible short-edge size as a factor of subject span.
MOVES = {
    "touch": (76, -16, 8, 13, 9, 1.08, 1.27),
    "place": (39, 8, 34, 12, 36, 1.13, 1.81),
    "build": (48, 20, -19, 18, 12, 1.52, 1.19),
    "turn": (67, -11, -6, 8, 7, 1.31, 1.19),
    "return": (39, 34, 17, 36, 18, 1.81, 1.44),
    "inside": (31, -16, 12, 3, -13, 1.36, 1.08),
    "finish": (56, -26, 11, 15, 5, 1.61, 1.19),
    "payoff": (52, 9, 19, 9, 7, 1.29, 1.47),
    "wide": (37, 19, 49, 9, 28, 1.36, 2.63),
    "title": (37, 49, 49, 28, 28, 2.63, 2.63),
}


def positive(value, name):
    require(type(value) in (int, float) and math.isfinite(value) and value > 0, f"{name} 需要正数")
    return value


def resolve(scene, target):
    if isinstance(target, str):
        item = scene.objects.get(target)
        require(item is not None, f"活动场景没有对象 {target!r}")
        return lambda: item.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation.copy()
    require(isinstance(target, list) and len(target) == 3 and
            all(type(x) in (float, int) and math.isfinite(x) for x in target),
            "framing 需要 target。可填对象名或世界坐标 [x, y, z]")
    return lambda: V(target)


def fit_distance(members, point, direction, rotation, lens, aspect):
    """Find the required camera distance for all evaluated corners with a 5% border per side."""
    graph = bpy.context.evaluated_depsgraph_get()
    right, up = rotation @ V((1, 0, 0)), rotation @ V((0, 1, 0))
    unit = lens/(18*.90)
    required = 0
    for source in members:
        item = source.evaluated_get(graph)
        if item.hide_render:
            continue
        for corner in item.bound_box:
            v = item.matrix_world @ V(corner) - point
            reach = max(abs(v.dot(right)), aspect*abs(v.dot(up)))
            required = max(required, v.dot(direction)+unit*reach)
    return required


def main():
    root = Path(sys.argv[sys.argv.index("--")+1]).resolve()
    m = read(root)
    destination = local(root, m["scene"])
    require(not destination.exists(), f"请用新 scene 文件名 {destination}")
    scene = bpy.context.scene
    cfg = m.get("framing", {})
    first = m["first_frame"]
    require(isinstance(cfg, dict), "framing 需为对象")
    scene.frame_start, scene.frame_end = first, first+frames(m)-1
    scene.render.fps, scene.render.fps_base = m["fps"], 1
    scene.render.resolution_x, scene.render.resolution_y = m["width"], m["height"]
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    for marker in scene.timeline_markers:
        if marker.camera:
            marker.camera = None
    group = bpy.data.collections.new("Timelapse cameras")
    scene.collection.children.link(group)
    previous = None
    for shot in m["shots"]:
        key, beat = shot["id"], shot.get("beat", "build")
        settings = {}
        for slug in ("default", "wide" if beat == "title" else beat, key):
            require(isinstance(cfg.get(slug, {}), dict), f"检查 framing.{slug}")
            settings.update(cfg.get(slug, {}))
        aim = resolve(scene, settings.get("target"))
        span = positive(settings.get("span"), f"{key} 的 span")
        members = []
        if settings.get("fit"):
            group_name = settings["fit"]
            bounds = bpy.data.collections.get(group_name)
            require(bounds is not None, f"{key} 未找到要保留在画内的集合 {group_name}")
            members = [item for item in bounds.all_objects if item.name in scene.objects
                       and item.type in ("MESH", "CURVE", "SURFACE", "FONT")]
            require(members, f"{key} 的 fit 集合没有可测量的几何对象")
        lens, a, b, e, f, start, end = MOVES.get(beat, MOVES["build"])
        lens = positive(settings.get("lens", lens), "lens")
        fstop = positive(settings.get("fstop", 8), "fstop")
        yaw = float(settings.get("azimuth", 0))
        require(math.isfinite(yaw), "azimuth 必须为有限角度")
        # A repeated beat gets a different angle on alternate cuts.
        if previous == beat:
            a, b, e, f, start, end = b+34, a+34, f+9, e+9, end, start
            previous = None
        else:
            previous = beat
        data = bpy.data.cameras.new(key)
        camera = bpy.data.objects.new(f"{key} {beat}", data)
        group.objects.link(camera)
        data.sensor_fit = "HORIZONTAL"
        data.sensor_width, data.lens = 36, lens
        data.dof.use_dof = "fstop" in settings
        data.dof.aperture_fstop = fstop
        data.clip_start = max(.0001, min(.1, span*.001))
        data.clip_end = max(1000, 100*span)
        title = shot.get("chapter") or beat
        scene.timeline_markers.new(f"{key} {title}", frame=first+shot["start"]).camera = camera
        if shot["start"] == 0:
            scene.camera = camera
        route, factor = [], 1
        for i in range(shot["start"], shot["end"]):
            frame = first+i
            scene.frame_set(frame)
            t = (i-shot["start"])/max(1, shot["end"]-shot["start"]-1)
            u = .19*t + .81*t*t*(3-2*t)
            az, el = math.radians(yaw+a+(b-a)*u), math.radians(e+(f-e)*u)
            direction = V((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))
            distance = span*(start+(end-start)*u)*max(1, m["width"]/m["height"])*lens/36
            focus = aim()
            rotation = (-direction).to_track_quat("-Z", "Y")
            if members:
                safe = fit_distance(members, focus, direction, rotation, lens, m["width"]/m["height"])
                factor = max(factor, safe/distance)
            route.append((frame, focus, direction, rotation, distance))
        # Apply one factor to the entire move to avoid a zoom pumping with each pose.
        print(f"{key} · 构图距离系数 {factor:.3f}")
        for frame, focus, direction, rotation, distance in route:
            distance *= factor
            camera.location = focus + direction*distance
            camera.rotation_euler = rotation.to_euler()
            for field in ("location", "rotation_euler"):
                camera.keyframe_insert(data_path=field, frame=frame)
            if data.dof.use_dof:
                data.dof.focus_distance = distance
                data.dof.keyframe_insert(data_path="focus_distance", frame=frame)
    scene.frame_set(first)
    require(not destination.exists(), "输出路径在生成期间已被占用")
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True, relative_remap=True)


if __name__ == "__main__":
    main()
