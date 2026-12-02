#!/usr/bin/env python3
"""精确几何裁切器：用 Figma 坐标 + 视口变换精确裁出节点。

视口变换（Figma 内部 API figma.viewport）：
    scale  = viewport.zoom * DPR
    origin = viewport.bounds.x - (screen_x_of_bounds_left) / scale
  更直接地：
    screen_px = (figma_xy - bounds.origin) * scale + bounds_screen_offset

因为 bounds 给的是"当前视口中心区域对应的 Figma 矩形"，
其中心与视口屏幕中心重合，所以：

    screen_cx = W/2 + (figma_x - bounds.center.x) * scale
    screen_cy = H/2 + (figma_y - bounds.center.y) * scale

用法:
  figma_crop_geo.py <截图.png> <输出.png> \
      --node <fx> <fy> <fw> <fh> \
      --vp <zoom> <bx> <by> <bw> <bh> <bw_px> <bh_px>
  其中 bw_px/bh_px 是视口在截图像素中的宽高。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png, write_png  # noqa: E402


def parse(argv):
    o = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            k = argv[i][2:]
            if k == "node":
                o[k] = [float(v) for v in argv[i + 1:i + 5]]
                i += 5
            elif k == "vp":
                o[k] = [float(v) for v in argv[i + 1:i + 8]]
                i += 8
            else:
                o[k] = float(argv[i + 1])
                i += 2
        else:
            i += 1
    return o


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    o = parse(sys.argv[3:])
    fx, fy, fw, fh = o["node"]
    zoom, bx, by, bw, bh, bw_px, bh_px = o["vp"]

    w, h, rgba = read_png(src)
    scale = zoom * 2.0          # DPR = 2
    # 视口中心 = bounds 中心 = 截图中视口区域中心
    vp_cx = bw_px / 2.0
    vp_cy = bh_px / 2.0
    b_cx = bx + bw / 2.0
    b_cy = by + bh / 2.0

    sx = round(vp_cx + (fx - b_cx) * scale)
    sy = round(vp_cy + (fy - b_cy) * scale)
    sw = round(fw * scale)
    sh = round(fh * scale)

    sx = max(0, min(sx, w - 1))
    sy = max(0, min(sy, h - 1))
    sw = max(1, min(sw, w - sx))
    sh = max(1, min(sh, h - sy))

    out = bytearray(sw * sh * 4)
    for y in range(sh):
        s = ((y + sy) * w + sx) * 4
        out[y * sw * 4:(y + 1) * sw * 4] = rgba[s:s + sw * 4]
    write_png(dst, sw, sh, out)
    print(f"-> {dst} {sw}x{sh}  px origin=({sx},{sy})  scale={scale:.4f}")


if __name__ == "__main__":
    main()
