#!/usr/bin/env python3
"""从 Figma 截图中按 Figma 绝对坐标裁出 393x852 真机画板。

用法:
    python3 tools/figma_extract_boards.py <tab.png> <outdir> --origin X,Y --scale S [--only id1,id2]

坐标来源：screens/_struct/page01_positions.json
变换：screen_px = origin + figma_coord * scale
  scale 由实测得出（zoom 标签 2%，DPR 2 -> 1.75 设备像素/Figma 单位）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png, write_png  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STRUCT = ROOT / "screens" / "_struct"


def load_boards(page="page01"):
    """返回顶层真机画板（parent 为页面总容器）及其 Figma 绝对坐标。"""
    if page == "page01":
        data = json.loads((STRUCT / "page01_positions.json").read_text())
        tops = [b for b in data
                if b.get("visible", True)
                and b.get("parent") == "最终确认_社交训练完整流程"
                and b["w"] == 393 and b["h"] == 852]
        # 去重：同名同坐标的嵌套 frame 只保留最外层（parent 是总容器）
        return tops
    return []


def crop(rgba, w, h, sx, sy, sw, sh):
    out = bytearray(sw * sh * 4)
    for y in range(sh):
        s = ((y + sy) * w + sx) * 4
        out[y * sw * 4:(y + 1) * sw * 4] = rgba[s:s + sw * 4]
    return out


def main():
    args = sys.argv[1:]
    src = Path(args[0])
    outdir = Path(args[1])
    ox = oy = 0.0
    scale = 1.75
    only = None
    page = "page01"
    for i, a in enumerate(args):
        if a == "--origin":
            ox, oy = (float(v) for v in args[i + 1].split(","))
        elif a == "--scale":
            scale = float(args[i + 1])
        elif a == "--only":
            only = set(args[i + 1].split(","))
        elif a == "--page":
            page = args[i + 1]
    outdir.mkdir(parents=True, exist_ok=True)

    w, h, rgba = read_png(src)
    boards = load_boards(page)
    if only:
        boards = [b for b in boards if b["id"] in only]
    print(f"source {src} {w}x{h}  origin=({ox},{oy}) scale={scale}")
    print(f"boards: {len(boards)}")

    manifest = []
    for b in boards:
        sx = int(round(ox + b["x"] * scale))
        sy = int(round(oy + b["y"] * scale))
        sw = int(round(b["w"] * scale))
        sh = int(round(b["h"] * scale))
        if sx < 0 or sy < 0 or sx + sw > w or sy + sh > h:
            print(f"  SKIP {b['id']} {b['name']:<14} -> ({sx},{sy},{sw},{sh}) out of bounds")
            continue
        out = crop(rgba, w, h, sx, sy, sw, sh)
        dst = outdir / f"{b['id'].replace(':', '_')}.png"
        write_png(dst, sw, sh, out)
        manifest.append({
            "id": b["id"], "name": b["name"], "figmaX": b["x"], "figmaY": b["y"],
            "px": sx, "py": sy, "pw": sw, "ph": sh, "file": dst.name,
        })
        print(f"  ok {dst.name:<16} {sw}x{sh} @({sx},{sy})  {b['name']}")

    (outdir / "manifest.json").write_text(json.dumps(
        {"src": str(src), "origin": [ox, oy], "scale": scale,
         "boards": manifest}, ensure_ascii=False, indent=1))
    print(f"-> {outdir/'manifest.json'}")


if __name__ == "__main__":
    main()
