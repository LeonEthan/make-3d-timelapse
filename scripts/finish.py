"""Encode a clean PNG master and inspect the movie the audience will actually play."""
from collections import deque
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

from project import (chapters, digest, dimensions, frames, keyframes, local, new_file, output,
                     png_ok, require, take_dir, tool, write_json)


def meta_file(m, path):
    lines = [";FFMETADATA1"]
    marks = chapters(m)
    for (start, _), end in zip(marks, [x for x, _ in marks[1:]] + [frames(m)]):
        lines.extend(["[CHAPTER]", f"TIMEBASE=1/{m['fps']}", f"START={start}", f"END={end}"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def card(text, detail, size, font_name, font_index, title=False):
    """Pre-rasterize the corner dateline or a centered end title. All copy comes from the project."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    w, h = size
    short = min(size)
    main = max(12, round(short * (.081 if title else .062)))
    small = max(9, round(short * (.032 if title else .031)))
    left, top = round(w*.048), round(h*.068)
    lines = [(text, main, (255, 253, 246, 255))]
    if detail:
        lines.append((detail, small, (238, 228, 204, 255) if title else (250, 247, 238, 255)))
    layout, height, gap = [], 0, round(short*(.032 if title else .014))
    for value, px, fill in lines:
        font = ImageFont.truetype(str(font_name), px, index=font_index)
        l, t, r, b = font.getbbox(value)
        require(r-l <= w*.86 and b-t < h*.2, f"字卡过长或画面太小，请调整文案 {value!r}")
        layout.append((value, font, fill, l, t, r-l, b-t))
        height += b-t
    height += (len(lines)-1)*gap
    y = (h-height)//2 if title else top
    sx = w if title else min(w, left+max(row[5] for row in layout)+main)
    sy = h if title else min(h, top+height+main)
    ink = Image.new("RGBA", (sx, sy))
    brush = ImageDraw.Draw(ink)
    for value, font, fill, l, t, width, line in layout:
        x = (w-width)//2 if title else left
        brush.text((x-l, y-t), value, font=font, fill=fill)
        y += line+gap
    if title:
        base = Image.new("RGBA", size, (9, 10, 12, 255))
    else:
        base = Image.new("RGBA", ink.size)
        mask = ink.getchannel("A")
        for radius, opacity in ((.18, 2.9), (.058, 1.6)):
            feather = mask.filter(ImageFilter.GaussianBlur(max(.7, main*radius)))
            layer = Image.new("RGBA", ink.size, (3, 7, 12, 0))
            layer.putalpha(feather.point(lambda a: min(202, round(a*opacity))))
            base.alpha_composite(layer, (0, max(1, main//24)))
    base.alpha_composite(ink)
    return base


def encode_cards(cmd, folder, size, m, font, font_index):
    try:
        from PIL import Image
    except ImportError as e:
        raise ValueError("使用 --font 需要在运行本命令的 Python 环境中安装 Pillow。") from e
    require(font.is_file(), f"字体不存在 {font}")
    @lru_cache(maxsize=5)
    def overlay(main, small, title):
        return card(main, small, size, font, font_index, title) if main else None

    segments = []
    for s in m["shots"]:
        title = s.get("kind") == "title"
        labels = [s] + s.get("stamps", [])
        start = s["start"]
        for label, end in zip(labels, [point["at"] for point in labels[1:]] + [s["end"]]):
            main = label.get("caption") or (m["title"] if title else "")
            segments.append((start, end, main, label.get("detail", ""), title))
            start = end
    require(any(seg[2] for seg in segments), "已指定字体，但没有可叠加的 caption 或片尾")
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        try:
            with proc.stdin:
                for start, end, main, small, title in segments:
                    layer = overlay(main, small, title)
                    for i in range(start, end):
                        if title:
                            rgb = layer.convert("RGB")
                        else:
                            with Image.open(folder / f"f{i:06d}.png") as src:
                                rgb = src.convert("RGB")
                            if layer is not None:
                                rgb.paste(layer, (0, 0), layer)
                        proc.stdin.write(rgb.tobytes())
        except BrokenPipeError as exc:
            raise ValueError("编码器提前退出，请检查 FFmpeg 的诊断。") from exc
        if proc.wait():
            raise ValueError(f"FFmpeg 退出码 {proc.returncode}")


def encode(args, m, cache):
    dest = new_file(args.out, (".mp4",))
    folder = (args.plates.expanduser().resolve() if args.plates
              else take_dir(args.project, args.profile, args.take))
    if not args.plates:
        meta = json.loads((folder / "render.json").read_text(encoding="utf-8"))
        require(cache == meta.get("inputs"), "场景或渲染参数已改变，请用新的 --take 重渲")
    require(0 <= args.crf <= 51, "CRF 范围为 0 至 51")
    n, fps = frames(m), m["fps"]
    size = dimensions(m, args.profile)
    w, h = dimensions(m, args.profile, args.width)
    invalid = [i for i in range(n) if not png_ok(folder / f"f{i:06d}.png", size)]
    require(not invalid, f"{len(invalid)} 帧缺失、损坏或规格不符。首批为 {invalid[:12]}，期望 {size} RGB 8 位 PNG")
    mix = None if args.silent else (args.audio or (local(args.project, m["audio"]) if m.get("audio") else None))
    if mix:
        mix = mix.expanduser().resolve()
        require(mix.is_file(), f"混音文件不存在 {mix}")
    with tempfile.TemporaryDirectory(prefix=".encode-", dir=dest.parent) as td:
        marks, partial = Path(td) / "marks.txt", Path(td) / "movie.mp4"
        meta_file(m, marks)
        cmd = [tool("ffmpeg"), "-hide_banner", "-v", "error", "-xerror", "-nostdin"]
        if args.font:
            cmd += ["-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{size[0]}x{size[1]}",
                    "-framerate", str(fps), "-i", "pipe:0"]
        else:
            pattern = str(folder).replace("%", "%%") + os.sep + "f%06d.png"
            cmd += ["-framerate", str(fps), "-start_number", "0", "-i", pattern]
        cmd += ["-f", "ffmetadata", "-i", str(marks)]
        if mix:
            cmd += ["-i", str(mix)]
        cmd += ["-map", "0:v:0", "-map_metadata", "-1", "-map_chapters", "1",
                "-metadata", f"title={m['title']}", "-vf",
                f"trim=end_frame={n},scale={w}:{h}:flags=lanczos:in_range=full:out_range=tv:"
                "out_color_matrix=bt709,setsar=1,format=yuv420p",
                "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
        if chapters(m):
            cmd += ["-force_key_frames", ",".join(f"{a/fps:.9f}" for a, _ in chapters(m))]
            for idx, (_, title) in enumerate(chapters(m)):
                cmd += [f"-metadata:c:{idx}", f"title={title}"]
        if mix:
            count = round(n*48000/fps)
            cmd += ["-map", "2:a:0", "-af", f"aresample=48000,asetpts=PTS-STARTPTS,apad,atrim=end_sample={count}",
                    "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2"]
        else:
            cmd += ["-an"]
        cmd += ["-t", f"{n/fps:.9f}", "-movflags", "+faststart", str(partial)]
        if args.font:
            encode_cards(cmd, folder, size, m, args.font.expanduser(), args.font_index)
        else:
            subprocess.run(cmd, check=True)
        require(partial.is_file() and partial.stat().st_size > 0, "未生成有效文件")
        require(not dest.exists(), f"已存在 {dest}")
        os.replace(partial, dest)
    print(f"{dest} · {w}×{h} · {n} 帧 · {'AAC' if mix else '无声'}，请执行 verify")


def spans(indices, minimum=1):
    runs = []
    for i in indices:
        if runs and i == runs[-1][1]:
            runs[-1][1] += 1
        else:
            runs.append([i, i+1])
    return [pair for pair in runs if pair[1]-pair[0] >= minimum]


def inspect_pixels(movie, m, has_audio):
    """Decode once, retaining only small luma thumbnails for temporal checks."""
    exe = tool("ffmpeg")
    meter = has_audio and "ebur128" in output([exe, "-hide_banner", "-filters"])
    cmd = [exe, "-hide_banner", "-nostats", "-nostdin", "-xerror", "-i", str(movie),
           "-map", "0:v:0", "-vf", "scale=96:54:flags=area,format=gray", "-vsync", "0",
           "-f", "rawvideo", "pipe:1"]
    if has_audio:
        cmd += ["-map", "0:a:0"]
        if meter:
            cmd += ["-af", "ebur128=peak=true:framelog=verbose"]
        cmd += ["-f", "null", "-"]
    count, previous, black, still, changes = 0, None, [], [], []
    cuts = {s["start"] for s in m["shots"]}
    history = deque(maxlen=3)
    flashes = []
    with tempfile.TemporaryFile() as log:
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log) as proc:
            while True:
                buf = proc.stdout.read(96*54)
                if not buf:
                    break
                if len(buf) != 96*54:
                    proc.kill()
                    raise ValueError("解码得到破损帧")
                light = sum(buf)/len(buf)
                if light < 6:
                    black.append(count)
                history.append(light)
                if len(history) == 3 and count not in cuts and count-1 not in cuts:
                    a, b, c = history
                    if abs(a-c) < 8 and abs(b-(a+c)*.5) > 26:
                        flashes.append(count-1)
                if previous is not None:
                    delta = sum(abs(x-y) for x, y in zip(previous, buf))/len(buf)
                    if delta < .14:
                        still.append(count)
                    if count not in cuts:
                        changes.append((round(delta, 3), count))
                previous = buf
                count += 1
            status = proc.wait()
        log.seek(0)
        notes = log.read().decode("utf-8", "replace")
        require(status == 0, "解码异常\n" + notes[-1600:])
    results = {"decoded_frames": count, "near_black": spans(black),
               "near_still": [[a-1, b] for a, b in spans(still, max(1, round(m["fps"]*.5)))],
               "possible_flashes": flashes, "largest_changes_inside_shots":
               [{"frame": i, "mean_abs_delta": d} for d, i in sorted(changes, reverse=True)[:6]]}
    if meter:
        for key, pattern in (("integrated_lufs", r"\bI:\s*([+-]?[\d.]+)\s*LUFS"),
                             ("true_peak_dbtp", r"Peak:\s*([+-]?[\d.]+)\s*dBFS")):
            values = re.findall(pattern, notes)
            results[key] = float(values[-1]) if values else None
    return results


def contact_sheet(movie, m, path):
    """Make a chronological sheet of unique head, middle and tail frames per shot."""
    indices = [k for s in m["shots"] for k in keyframes(s)]
    cols = min(3, len(indices))
    rows = math.ceil(len(indices)/cols)
    w, h = (180, 320) if m["height"] > m["width"] else (320, 180)
    require(rows*(h+4) < 60000, "缩略图过高，请拆分时间线后再拼图")
    select = "+".join(f"eq(n\\,{i})" for i in indices)
    filt = (f"select={select},scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,tile={cols}x{rows}:padding=4:margin=4:color=0x181818")
    subprocess.run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
                    "-i", str(movie), "-vf", filt, "-frames:v", "1", "-q:v", "2", "-update", "1", str(path)], check=True)
    require(path.is_file() and path.stat().st_size > 0, "抽帧图生成失败")
    return indices


def verify(args, m):
    movie = args.video.expanduser().resolve()
    require(movie.is_file(), f"没有找到电影 {movie}")
    report = new_file(args.report, (".json",)) if args.report else None
    sheet = new_file(args.sheet, (".jpg", ".png")) if args.sheet else None
    probe = [tool("ffprobe"), "-v", "error", "-of", "json"]
    data = json.loads(output(probe + ["-show_streams", "-show_chapters", "-show_format", str(movie)]))
    videos = [s for s in data["streams"] if s["codec_type"] == "video"]
    audio = [s for s in data["streams"] if s["codec_type"] == "audio"]
    require(videos, "缺少视频轨")
    v, n, fps = videos[0], frames(m), m["fps"]
    expected = dimensions(m, args.profile, args.width)
    seconds = n/fps
    failures, notes = [], []
    def expect(ok, problem):
        if not ok:
            failures.append(problem)

    expect(len(videos) == 1 and (v["width"], v["height"]) == expected, f"画面应为单轨 {expected}")
    expect(v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p", "期待 H.264 yuv420p")
    expect(all(v.get(k) == "bt709" for k in ("color_space", "color_primaries", "color_transfer"))
           and v.get("color_range") == "tv", "检查 BT.709 色彩标记和范围")
    expect(v.get("sample_aspect_ratio", "1:1") == "1:1", "非方形像素")
    expect(abs(float(v.get("duration", -1)) - seconds) <= .002, "画面时长与分镜不一致")
    stamps = json.loads(output(probe + ["-select_streams", "v:0", "-show_frames", "-show_entries",
                                         "frame=best_effort_timestamp_time,key_frame", str(movie)]))["frames"]
    expect(len(stamps) == n, f"应有 {n} 帧，实得 {len(stamps)}")
    drift = max((abs(float(frame.get("best_effort_timestamp_time", -1))-i/fps)
                 for i, frame in enumerate(stamps)), default=1)
    expect(drift <= .001, f"显示时间戳误差 {drift:.6f}s 超过 1 ms")
    marks, actual = chapters(m), data.get("chapters", [])
    expect(len(marks) == len(actual), "章节数与清单不同")
    for j, ((i, label), entry) in enumerate(zip(marks, actual)):
        end = marks[j+1][0] if j+1 < len(marks) else n
        expect(abs(float(entry["start_time"])-i/fps) <= .002 and abs(float(entry["end_time"])-end/fps) <= .002
               and entry.get("tags", {}).get("title") == label, f"章节不符 {label}")
        expect(i < len(stamps) and stamps[i]["key_frame"], f"章节入口非关键帧 {label}")
    want_audio = not args.silent and bool(args.expect_audio or m.get("audio"))
    expect(len(audio) == int(want_audio), "音轨数与清单不同，显式变体可加 --silent 或 --expect-audio")
    if audio:
        a = audio[0]
        expect((a["codec_name"], a.get("sample_rate"), a.get("channels")) == ("aac", "48000", 2), "期待 AAC 48 kHz 双声道")
        expect(abs(float(a.get("start_time", -1))) <= .025 and abs(float(a.get("duration", -1))-seconds) <= .025,
               "音轨起点或时长偏差超过 25 ms")
    stats = inspect_pixels(movie, m, bool(audio))
    expect(stats["decoded_frames"] == n, "完整解码帧数不符")
    if audio and (stats.get("integrated_lufs") is None or stats["integrated_lufs"] <= -69.9):
        notes.append("未取得有效响度，检查静音、片长或 ebur128 支持")
    if audio and stats.get("true_peak_dbtp") is None:
        notes.append("真峰值不可用，请检查静音段或使用其他表头复测")
    elif audio and stats["true_peak_dbtp"] > -1:
        notes.append("真峰值高于 -1 dBTP，复听并检查交付响度")
    for key, label in (("near_black", "近黑"), ("near_still", "近静止"), ("possible_flashes", "可能闪帧")):
        if stats[key]:
            notes.append(f"{label} {stats[key][:12]}，对照创作意图复核")
    record = dict(file=movie.name, sha256=digest(movie), fps=fps, seconds=seconds, size=[v["width"], v["height"]],
                  max_pts_error_seconds=round(drift, 8), chapters=len(actual), audio_tracks=len(audio),
                  errors=failures, review=notes, **stats)
    if sheet and not failures:
        record["sheet_frames"] = contact_sheet(movie, m, sheet)
    if report:
        write_json(report, record)
    print(json.dumps(record, indent=2, ensure_ascii=False))
    require(not failures, f"共 {len(failures)} 项技术检查未通过。")
    print("技术检查通过。请再核对成片构图、史实、字形、动作与声音同步。")
