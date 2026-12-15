#!/usr/bin/env python3
"""Portable 3D timelapse project tools. Run this file from any working directory."""
import argparse
import csv
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
from project import (KIT, REVIEW_FIELDS, SOURCE_FIELDS, audit, check, digest, dimensions, frames,
                     keyframes, local, new_file, output, png_ok, read, require, take_dir, tool, write_json)
from rhythm import ACTIONS, storyboard


def blender_version():
    return output([tool("blender"), "--version"]).splitlines()[0]


def doctor(_):
    print(f"Python {platform.python_version()} · {platform.system()} {platform.machine()} · "
          f"{os.cpu_count()} threads · {shutil.disk_usage(Path.cwd()).free / 2**30:.1f} GiB available here")
    print("Pillow", "可用" if importlib.util.find_spec("PIL") else "未安装，仅内置字卡需要")
    for name in ("blender", "ffmpeg", "ffprobe"):
        try:
            exe = tool(name)
            version = output([exe, "--version" if name == "blender" else "-version"]).splitlines()[0]
            print(version, "→", exe)
            if name == "ffmpeg":
                for option, probes in (("-encoders", ["libx264", "aac"]), ("-filters", ["ebur128", "tile"])):
                    found = output([exe, "-hide_banner", option])
                    for probe in probes:
                        print(" ", probe, "可用" if re.search(r"\b" + probe + r"\b", found) else "未检出")
        except (ValueError, OSError, subprocess.CalledProcessError, IndexError) as err:
            print(name, "未就绪", err)


def create(args):
    root = args.project
    match = re.fullmatch(r"(\d+)[xX×](\d+)", args.size or ("960x540" if args.demo else "1920x1080"))
    require(match, "--size 示例 1920x1080")
    w, h = map(int, match.groups())
    seconds = args.seconds if args.seconds is not None else (24 if args.demo else 30)
    require(math.isfinite(seconds) and seconds > 0 and args.fps > 0, "时长和帧率应为正数")
    total = round(seconds * args.fps)
    title = args.title or ("向阳的一季" if args.demo else "未命名短片")
    doc = dict(schema=1, title=title, fps=args.fps, width=w, height=h,
               preview_long_edge=640, first_frame=1, scene="scene.blend", dependencies=[],
               audio="mix.wav" if args.demo else None, shots=[])
    originals = []
    if args.arc or args.demo:
        doc["arc"] = args.arc or "nature"
        doc["shots"] = storyboard(doc["arc"], total, args.fps, args.demo)
        shift = {"place": -2, "nature": 0, "craft": 3, "event": 5, "open": -5}
        doc["music"] = {"transpose": shift[doc["arc"]], "air": 1.0 if args.demo else 0}
    else:
        doc["shots"].append(dict(id="s01", start=0, end=total, chapter="", caption="",
                                 action="", camera="", sources=[]))
    if args.demo:
        require(total >= 12, "演示需至少 12 帧")
        from example import customize
        customize(doc)
        for code, role, file in (("M01", "虚构花田场景与动画", "build_scene.py"),
                                 ("A01", "合成器声部和环境声", "sound.py")):
            originals.append(dict(id=code, kind="original", claim=role, creator="示例生成器",
                                  file=file, confidence="虚构"))
    check(doc)
    assets = KIT / "assets"
    templates = ["brief.md"]
    if args.arc or args.demo:
        templates.append("sound.py")
    if args.demo:
        templates.append("build_scene.py")
    for name in templates:
        require((assets / name).is_file(), f"缺少模板，请确认已复制完整技能目录 {name}")
    root.mkdir(parents=True, exist_ok=True)
    require(not any(root.iterdir()), f"请指定空目录或新工程路径，已保留现有内容 {root}")
    for name in ("media", "work", "delivery"):
        (root / name).mkdir()
    write_json(root / "film.json", doc)
    for file, fields, rows in (("sources.csv", SOURCE_FIELDS, originals), ("review.csv", REVIEW_FIELDS, [])):
        with (root / file).open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    for name in templates:
        shutil.copyfile(assets / name, root / name)
    if args.demo:
        print("演示源文件已写入。先用 Blender 运行 build_scene.py，再用 Python 运行 sound.py。")
    elif args.arc:
        print("已生成分镜草案与配乐脚本。请按场景改写实际对象、机位、章节、动作和声音落点。")
    print(f"工程 {root} · {w}×{h} · {args.fps} fps · {total} 帧 · {total/args.fps:.3f}s")


def plan(args, m):
    fps = m["fps"]
    n = frames(m)
    print(f"{m['title']} · {n} 帧，{fps} fps，{n/fps:.3f}s，Blender {m['first_frame']}..{m['first_frame']+n-1}")
    for profile in ("preview", "final"):
        w, h = dimensions(m, profile)
        print(f"{profile} {w}×{h}  以未压缩 RGB 估算 {w*h*3*n/2**30:.2f} GiB")
    for shot in m["shots"]:
        a, b = shot["start"], shot["end"]
        print(f"{shot['id']} [{a}, {b})  {a/fps:.3f}–{b/fps:.3f}s  "
              f"{shot.get('chapter','')}  {shot.get('action','')}  抽检 {keyframes(shot)}")
        if args.beats:
            hit = shot.get("hit")
            if hit is not None:
                print(f"  动作与声音落点 {hit}f · {hit/fps:.3f}s · 48kHz 样本 {round(48000*hit/fps)}")
            print("  ", " · ".join(shot[k] for k in ("camera", "light", "sound") if shot.get(k)))
            for label in shot.get("stamps", []):
                print(f"  {label['at']}f · {label['caption'] or '撤下角标'}")
    if args.seconds_per_frame is not None:
        require(math.isfinite(args.seconds_per_frame) and args.seconds_per_frame > 0, "请填写实测每帧秒数")
        print(f"仅估渲染 {(args.seconds_per_frame*n)/60:.1f} 分钟，另计准备、编码和验片。")
    if args.audit:
        audit(args.project, m)


def choose(args, m):
    if args.frames is not None:
        require(not args.keys and args.step == 1, "--frames 不与 --step 或 --keys 混用")
        require(all(0 <= x < frames(m) for x in args.frames), "请求帧超出时间线")
        return sorted(set(args.frames))
    require(args.step > 0 and (not args.keys or args.step == 1), "--step 应为正数，不能与 --keys 混用")
    wanted = set(args.shots or ())
    require(wanted <= {s["id"] for s in m["shots"]}, "镜头编号不在 film.json 中")
    picked = set()
    for s in m["shots"]:
        if not wanted or s["id"] in wanted:
            picked.update(keyframes(s) if args.keys else range(s["start"], s["end"], args.step))
            picked.add(s["end"] - 1)
    return sorted(picked)


def camera(args, m):
    model = args.model.expanduser().resolve()
    require(model.is_file() and model.suffix.lower() == ".blend", "请用 --model 指向已有可信 .blend")
    destination = new_file(local(args.project, m["scene"]), (".blend",))
    require(m.get("framing"), "请先在 film.json 填写 framing 的 target 和 span，参见工具手册")
    subprocess.run([tool("blender"), "--background", "--factory-startup", "--disable-autoexec", str(model),
                    "--python-exit-code", "1", "--python", str(KIT / "scripts" / "camera.py"),
                    "--", str(args.project)], check=True)
    require(destination.is_file(), "Blender 未保存摄影机工程")
    print(f"{destination} · 已写入可编辑机位，请先试渲 --keys")


def inputs(root, m, profile):
    files = [m["scene"]] + m.get("dependencies", [])
    return dict(size=list(dimensions(m, profile)), fps=m["fps"], first_frame=m["first_frame"],
                files={f: digest(local(root, f)) for f in files})


def identity(args, m):
    require(args.samples is None or args.samples >= 1, "--samples 应为正数")
    return dict(inputs=inputs(args.project, m, args.profile), samples=args.samples,
                blender=blender_version(), worker=digest(KIT / "scripts" / "render_frames.py"))


def render(args, m):
    root = args.project
    indices = choose(args, m)
    meta = identity(args, m)
    folder = take_dir(root, args.profile, args.take)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = folder / "render.json"
    if stamp.is_file():
        require(json.loads(stamp.read_text(encoding="utf-8")) == meta,
                "场景、依赖、采样、渲染器或画幅设置已变。请换一个 --take 版本号。")
    else:
        require(not any(folder.iterdir()), f"目录有其他文件且无渲染记录，换一个 --take {folder}")
        with stamp.open("x", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
    pending = [i for i in indices if not png_ok(folder / f"f{i:06d}.png", meta["inputs"]["size"])]
    print(f"{folder} · 已核验 {len(indices)-len(pending)} 帧 · 待渲染 {len(pending)} 帧", flush=True)
    if not pending:
        return
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="frames-") as tmp:
        job = Path(tmp) / "job.json"
        write_json(job, dict(directory=str(folder), frames=pending, fps=m["fps"], first_frame=m["first_frame"],
                             size=meta["inputs"]["size"], samples=args.samples))
        subprocess.run([tool("blender"), "--background", "--factory-startup", "--disable-autoexec",
                        str(local(root, m["scene"])), "--python-exit-code", "1", "--python",
                        str(KIT / "scripts" / "render_frames.py"), "--", str(job)], check=True)
    bad = [i for i in pending if not png_ok(folder / f"f{i:06d}.png", meta["inputs"]["size"])]
    require(not bad, f"存在无效帧，重跑本命令补帧，首批为 {bad[:12]}")
    require(meta["inputs"] == inputs(root, m, args.profile), "渲染中输入发生变化，请另开 --take 重渲")
    print(f"本批含启动平均 {(time.monotonic()-start)/len(pending):.3f} 秒/帧")


def main():
    cli = argparse.ArgumentParser(description="三维延时短片工具。子命令后加 --help 查看选项。")
    sub = cli.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="检查工具、可用空间和编码器")
    commands = {}
    for key, desc in (("init", "建立新工程"), ("plan", "校验时间线、预算和素材"),
                      ("camera", "在独立的 Blender 工程副本里生成可编辑的运镜初稿"),
                      ("render", "渲染或续跑 Blender 帧"), ("encode", "合成 H.264 MP4"),
                      ("verify", "逐帧解码、检查时间戳和声音，输出抽帧图和报告")):
        p = sub.add_parser(key, help=desc)
        p.add_argument("project", type=Path, help="含 film.json 的项目目录")
        commands[key] = p
        if key in ("render", "encode", "verify"):
            p.add_argument("--profile", choices=("preview", "final"), default="preview", help="默认 preview")
        if key in ("render", "encode"):
            p.add_argument("--take", default="v01", help="缓存版本，默认 v01")
        if key in ("encode", "verify"):
            p.add_argument("--width", type=int, help="等比缩小版的像素宽度")
            audio = p.add_mutually_exclusive_group()
            audio.add_argument("--silent", action="store_true", help="显式无声版")
            if key == "encode":
                audio.add_argument("--audio", type=Path, help="覆盖清单混音")
            else:
                audio.add_argument("--expect-audio", action="store_true", help="要求有音轨")
    p = commands["init"]
    p.add_argument("--title")
    p.add_argument("--size", help="如 1080x1920")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--seconds", type=float)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--arc", choices=tuple(ACTIONS), help="按场景和片长生成可改写的分镜、运镜和声音落点")
    mode.add_argument("--demo", action="store_true", help="附带独立虚构花田示例，仅用于试跑")
    p = commands["plan"]
    p.add_argument("--audit", action="store_true", help="核对 sources.csv 与镜头引用")
    p.add_argument("--beats", action="store_true", help="显示各镜机位、光线和同步提示")
    p.add_argument("--seconds-per-frame", type=float)
    commands["camera"].add_argument("--model", type=Path, required=True, help="供摄影机跟拍的 Blender 场景")
    p = commands["render"]
    limits = p.add_mutually_exclusive_group()
    limits.add_argument("--frames", type=int, nargs="+", help="影片帧号，从零开始")
    limits.add_argument("--shots", nargs="+", help="镜头代号列表")
    p.add_argument("--keys", action="store_true", help="抽每镜首、中、尾帧")
    p.add_argument("--step", type=int, default=1, help="按间隔抽帧，并保留每镜尾帧")
    p.add_argument("--samples", type=int, help="覆盖 Cycles 采样数")
    p = commands["encode"]
    p.add_argument("--out", type=Path, required=True, help="新 MP4 路径")
    p.add_argument("--plates", type=Path, help="外部 f000000.png 序列目录")
    p.add_argument("--font", type=Path, help="传入字体后才会把 caption 叠到画面上")
    p.add_argument("--font-index", type=int, default=0)
    p.add_argument("--crf", type=int, default=17)
    p = commands["verify"]
    p.add_argument("video", type=Path)
    p.add_argument("--sheet", type=Path, help="抽帧图 .jpg 或 .png")
    p.add_argument("--report", type=Path, help="复核报告 .json")
    args = cli.parse_args()
    if args.cmd == "doctor":
        return doctor(args)
    args.project = args.project.expanduser().resolve()
    if args.cmd == "init":
        return create(args)
    m = read(args.project)
    if args.cmd == "plan":
        return plan(args, m)
    if args.cmd == "camera":
        return camera(args, m)
    if args.cmd == "render":
        return render(args, m)
    if args.cmd == "encode":
        from finish import encode
        cache = None if args.plates else inputs(args.project, m, args.profile)
        return encode(args, m, cache)
    from finish import verify
    return verify(args, m)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, csv.Error, subprocess.CalledProcessError) as exc:
        print(f"错误 · {exc}", file=sys.stderr)
        sys.exit(2)
