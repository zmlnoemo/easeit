#!/usr/bin/env python3
"""生成把 Figma 画布平移到目标 origin 的 WheelEvent JS。

用法:
    python3 tools/figma_pan_js.py <cur_x>,<cur_y> <tgt_x>,<tgt_y> [chunk]
输出可直接塞进 Runtime.evaluate 的 JS 字符串。
"""
import sys

WHEEL_PX = 240


def pan_js(cur, tgt, chunk=20):
    dx = tgt[0] - cur[0]
    dy = tgt[1] - cur[1]
    nx = int(round(dx / WHEEL_PX))
    ny = int(round(dy / WHEEL_PX))
    parts = []
    if nx:
        sign = -100 if nx > 0 else 100
        parts.append(f"for(var i=0;i<{abs(nx)};i++)c.dispatchEvent(new WheelEvent('wheel',{{deltaX:{sign},deltaY:0,clientX:cx,clientY:cy,bubbles:true,cancelable:true}}));")
    if ny:
        sign = -100 if ny > 0 else 100
        parts.append(f"for(var i=0;i<{abs(ny)};i++)c.dispatchEvent(new WheelEvent('wheel',{{deltaX:0,deltaY:{sign},clientX:cx,clientY:cy,bubbles:true,cancelable:true}}));")
    body = "".join(parts)
    return (
        "var c=document.querySelector('canvas');"
        "var r=c.getBoundingClientRect();"
        "var cx=r.x+r.width/2,cy=r.y+r.height/2;"
        + body
        + f"/* dx={dx} dy={dy} nx={nx} ny={ny} */"
    )


def main():
    cur = tuple(float(v) for v in sys.argv[1].split(","))
    tgt = tuple(float(v) for v in sys.argv[2].split(","))
    print(pan_js(cur, tgt))


if __name__ == "__main__":
    main()
