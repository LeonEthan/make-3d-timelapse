"""Shared, dependency-free project and file validation for the command line."""
import csv
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SOURCE_FIELDS = ("id", "kind", "claim", "creator", "source", "locator", "accessed",
                 "rights", "file", "changes", "confidence", "notes")
REVIEW_FIELDS = ("version", "shot", "frames", "problem", "hypothesis", "change",
                 "compare", "result", "cost", "decision", "recheck")
PNG_HEADER = b"\x89PNG\r\n\x1a\n"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tool(name):
    var = name.upper() + "_BIN"
    path = shutil.which(os.environ.get(var) or name)
    require(path, f"找不到 {name}。请设置 {var} 为可执行文件的路径，或加入 PATH。")
    return str(Path(path).absolute())


def output(cmd, **kwargs):
    return subprocess.check_output(cmd, text=True, encoding="utf-8", errors="replace", **kwargs)


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def local(root, name):
    require(isinstance(name, str) and name.strip() and not Path(name).is_absolute(),
            f"工程内引用须为相对路径 {name!r}")
    path = (root / name).resolve()
    require(root in path.parents, f"引用超出工程目录 {name!r}")
    return path


def new_file(path, suffix):
    path = path.expanduser().absolute()
    require(path.suffix.lower() in suffix, f"输出扩展名应为 {' / '.join(suffix)}")
    require(not path.exists() and not path.is_symlink(), f"已存在，请换文件名 {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def digest(path):
    require(path.is_file(), f"缺少文件 {path}")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def token(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value),
            f"代号仅限英文字母、数字、下划线、连字符，首位用字母或数字 {value!r}")
    return value


def number(value, name, low=1, high=999999):
    require(type(value) is int and low <= value <= high, f"{name} 应为 {low} 到 {high} 的整数")
    return value


def plain(value, name):
    require(isinstance(value, str) and not re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", value), f"{name} 需要单行文字")
    return value


def check(m):
    require(isinstance(m, dict) and m.get("schema") == 1, "film.json 的 schema 应为 1")
    require(plain(m.get("title"), "title").strip(), "缺少片名")
    for key in ("width", "height", "preview_long_edge"):
        require(number(m.get(key), key, 2, 32768) % 2 == 0, f"{key} 必须为偶数")
    number(m.get("fps"), "fps", 1, 240)
    number(m.get("first_frame"), "first_frame", -1048574, 1048574)
    require(isinstance(m.get("dependencies", []), list), "dependencies 应为文件路径列表")
    require(isinstance(m.get("shots"), list) and m["shots"], "至少写一个镜头")
    seen, cursor = set(), 0
    for shot in m["shots"]:
        require(isinstance(shot, dict), "shots 内每项都应为对象")
        key = token(shot.get("id"))
        require(key not in seen, f"镜号重复 {key}")
        seen.add(key)
        start = number(shot.get("start"), f"{key}.start", 0)
        end = number(shot.get("end"), f"{key}.end", 1, 1000000)
        require(start == cursor, f"{key} 的 start 应为 {cursor}，当前 {start} 存在空隙或重叠")
        require(end > start, f"{key} 的 end 必须大于 start")
        cursor = end
        require(shot.get("kind", "shot") in ("shot", "title"), f"{key}.kind 只接受 shot 或 title")
        if "hit" in shot:
            number(shot["hit"], f"{key}.hit", start, end-1)
        for name in ("chapter", "caption", "detail", "action", "camera", "sound", "light", "beat"):
            plain(shot.get(name, ""), f"{key}.{name}")
        stamps, last = shot.get("stamps", []), start
        require(isinstance(stamps, list), f"{key}.stamps 应为角标列表")
        require(not stamps or shot.get("kind") != "title", f"{key} 片名卡请直接设置 caption 与 detail")
        for label in stamps:
            require(isinstance(label, dict), f"{key} 的角标须包含 at 和 caption")
            last = number(label.get("at"), f"{key}.stamps.at", last+1, end-1)
            plain(label.get("caption"), f"{key}.stamps.caption")
            plain(label.get("detail", ""), f"{key}.stamps.detail")
        refs = shot.get("sources", [])
        require(isinstance(refs, list), f"{key}.sources 应为资料代号列表")
        for item in refs:
            token(item)
    require(m["first_frame"] + cursor - 1 <= 1048574, "超出可用帧号范围")
    require(not any(s.get("chapter") for s in m["shots"]) or m["shots"][0].get("chapter"),
            "采用章节时，请为首镜填写 chapter")


def read(root):
    m = json.loads((root / "film.json").read_text(encoding="utf-8-sig"))
    check(m)
    for path in [m.get("scene")] + m.get("dependencies", []):
        local(root, path)
    if m.get("audio") is not None:
        local(root, m["audio"])
    return m


def frames(m):
    return m["shots"][-1]["end"]


def dimensions(m, profile, width=None):
    w, h = m["width"], m["height"]
    if profile == "preview":
        fac = min(1.0, m["preview_long_edge"] / max(w, h))
        w, h = (max(2, round(x * fac / 2) * 2) for x in (w, h))
    if width is not None:
        require(2 <= width <= w and width % 2 == 0, f"输出宽度须为不超过 {w} 的正偶数")
        h, w = max(2, round(width * h / w / 2) * 2), width
    return w, h


def chapters(m):
    return [(s["start"], s["chapter"]) for s in m["shots"] if s.get("chapter")]


def keyframes(shot):
    return sorted({shot["start"], (shot["start"] + shot["end"] - 1) // 2, shot["end"] - 1})


def take_dir(root, profile, take):
    return local(root, f"work/{profile}/{token(take)}")


def png_ok(path, size):
    """Check format, dimensions, every chunk boundary and CRC before trusting a cached frame."""
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with path.open("rb") as f:
            if f.read(8) != PNG_HEADER:
                return False
            first, data = True, False
            while True:
                length, tag = struct.unpack(">I4s", f.read(8))
                if length > 256 * 1024 * 1024:
                    return False
                chunk = f.read(length)
                if len(chunk) != length or zlib.crc32(chunk, zlib.crc32(tag)) != struct.unpack(">I", f.read(4))[0]:
                    return False
                if first:
                    if tag != b"IHDR" or length != 13 or struct.unpack(">II", chunk[:8]) != tuple(size):
                        return False
                    if chunk[8] != 8 or chunk[9] != 2:
                        return False
                    first = False
                elif tag == b"IDAT":
                    data |= length > 0
                elif tag == b"IEND":
                    return data and length == 0 and not f.read(1)
    except (OSError, struct.error):
        return False


def audit(root, m):
    """Validate the reference ledger mechanically. Human review still decides credibility and rights."""
    used = {ref for s in m["shots"] for ref in s.get("sources", [])}
    ids = set()
    with (root / "sources.csv").open("r", encoding="utf-8-sig", newline="") as f:
        data = csv.DictReader(f)
        require(data.fieldnames and set(SOURCE_FIELDS) <= set(data.fieldnames), "sources.csv 缺列，请对照初始模板")
        for row in data:
            require(None not in row and None not in row.values(), f"资料表第 {data.line_num} 行列数有误")
            key = token(row["id"])
            require(key not in ids, f"资料代号重复 {key}")
            ids.add(key)
            kind = row["kind"]
            require(kind in {"fact", "reference", "asset", "original", "hypothesis"}, f"{key} 的 kind 无法识别")
            require(row["claim"].strip(), f"{key} 缺少要点或用途")
            if kind in {"fact", "reference", "asset"}:
                require(row["source"].strip() and row["accessed"].strip(), f"{key} 缺来源或查阅日期")
            if kind == "asset":
                require(all(row[x].strip() for x in ("creator", "rights", "file")),
                        f"{key} 缺作者、使用依据或本地文件")
            if row["file"]:
                path = local(root, row["file"])
                print(f"  {key}  SHA256 {digest(path)}  {row['file']}")
    require(not used - ids, "分镜引用了不存在的资料代号 " + ", ".join(sorted(used - ids)))
    unlinked = [s["id"] for s in m["shots"] if not s.get("sources")]
    if unlinked:
        print("复核未关联资料的镜头", ", ".join(unlinked))
    if ids - used:
        print("未在镜头中引用", ", ".join(sorted(ids - used)))
    print(f"资料表 {len(ids)} 条，已检查字段、引用和本地文件。可信度与授权范围由制作者复核。")
