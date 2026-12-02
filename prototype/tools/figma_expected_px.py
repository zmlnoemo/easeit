#!/usr/bin/env python3
"""计算 Figma 节点在截图中的期望像素尺寸。

用法:
  python3 tools/figma_expected_px.py <zoom_percent> <figma_w> <figma_h>
  -> 输出 "宽 高"

zoom 是 Figma 左下角显示的缩放百分比（如 204 表示 204%），
截图分辨率为 device pixel（DPR=2）。
"""
import sys


def main():
    if len(sys.argv) < 4:
        print("用法: figma_expected_px.py <zoom%> <w> <h>")
        return
    zoom = float(sys.argv[1]) / 100.0
    w = float(sys.argv[2])
    h = float(sys.argv[3])
    dpr = 2.0
    print(int(round(w * zoom * dpr)), int(round(h * zoom * dpr)))


if __name__ == "__main__":
    main()
