#!/usr/bin/env python3
"""从 specs_main.json 生成高保真交互原型：
- 每个画板渲染为独立的 .screen 区块（绝对定位 1:1）
- 统一导航逻辑：主页面 → 训练选择 → 自定义选择 → 实战选择 → 练习/实战 → 结算 → 评估报告 → 复盘 → 记录
- 保留设计稿真实文案、颜色、图标素材
"""
import json
import struct
import zlib
from pathlib import Path

SPECS = Path("screens/_struct/specs_main.json")
ASSETS = Path("screens/assets")
OUT = Path("screens/generated")
OUT.mkdir(parents=True, exist_ok=True)
MIN_FS = 7.0

# 图片填充节点 → 素材文件
IMG_MAP = {}

# 页面 key → 设计稿原图（相对 screens/generated/）
# API 导出原图优先，缺失时用离线渲染基准（tools/offline_ref.py）
REF_IMG = {
    "home": "../主页面_1213_1809.png",
    "define_social": "../定义社交_1041_2084.png",
    "define_social2": "../offline_ref/define_social2_1616_4868.png",
    "live_screen": "../offline_ref/live_screen_896_1085.png",
    "live_screen2": "../offline_ref/live_screen2_586_374.png",
    "practice": "../offline_ref/practice_1288_1438.png",
    "report": "../offline_ref/report_1273_1703.png",
    "review": "../offline_ref/review_1185_1621.png",
}

# 导航关系：key -> (可点击跳转目标列表, 标记热点)
NAV = {
    "home": ["train_select", "live_select", "records"],
    "train_select": ["custom_select1", "custom_select2", "live_select"],
    "custom_select1": ["custom_select2", "practice"],
    "custom_select2": ["practice", "live_screen"],
    "live_select": ["live_screen"],
    "live_screen": ["settlement"],
    "practice": ["settlement"],
    "settlement": ["report", "review"],
    "report": ["review", "review_suggest1"],
    "review": ["review_suggest1", "records", "transfer"],
    "review_suggest1": ["review_suggest2", "transfer"],
    "review_suggest2": ["transfer", "records"],
    "transfer": ["records", "practice"],
    "records": ["review", "report"],
    "define_social": ["custom_select2"],
    "define_social2": ["custom_select2"],
}


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def png_rgba(path):
    raw = Path(path).read_bytes()
    pos = 8
    W = H = ct = 0
    idat = b""
    while pos < len(raw):
        ln = struct.unpack(">I", raw[pos:pos+4])[0]
        typ = raw[pos+4:pos+8]
        data = raw[pos+8:pos+8+ln]
        if typ == b"IHDR":
            W, H, _bd, ct = struct.unpack(">IIBB", data[:10])
        elif typ == b"IDAT":
            idat += data
        pos += 12 + ln
    d = zlib.decompress(idat)
    nch = {0:1, 2:3, 4:2, 6:4}[ct]
    stride = W*nch
    pix = bytearray(H*stride); prev = bytearray(stride); i = 0
    for yy in range(H):
        ft = d[i]; i += 1
        line = bytearray(d[i:i+stride]); i += stride
        if ft == 1:
            for k in range(nch, stride): line[k] = (line[k]+line[k-nch]) & 255
        elif ft == 2:
            for k in range(stride): line[k] = (line[k]+prev[k]) & 255
        elif ft == 3:
            for k in range(stride):
                a = line[k-nch] if k >= nch else 0
                line[k] = (line[k]+((a+prev[k])>>1)) & 255
        elif ft == 4:
            for k in range(stride):
                a = line[k-nch] if k >= nch else 0
                b = prev[k]
                c = prev[k-nch] if k >= nch else 0
                pp = a+b-c
                pa, pb, pc = abs(pp-a), abs(pp-b), abs(pp-c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[k] = (line[k]+pr) & 255
        pix[yy*stride:(yy+1)*stride] = line
        prev = line
    rgba = bytearray(W*H*4)
    for y in range(H):
        o = y*stride
        for x in range(W):
            i2 = o+x*nch; j = (y*W+x)*4
            if ct == 6: rgba[j:j+4] = pix[i2:i2+4]
            elif ct == 2: rgba[j:j+3] = pix[i2:i2+3]; rgba[j+3] = 255
            elif ct == 0:
                v = pix[i2]; rgba[j]=rgba[j+1]=rgba[j+2]=v; rgba[j+3]=255
            elif ct == 4:
                v = pix[i2]; rgba[j]=rgba[j+1]=rgba[j+2]=v; rgba[j+3]=pix[i2+1]
    return W, H, bytes(rgba)


def encode_png(w, h, rgba):
    comp = zlib.compress(b"".join(b"\x00"+rgba[y*w*4:(y+1)*w*4] for y in range(h)), 9)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def crop(src, dst, x, y, w, h, scale=2, transparent=False):
    W, H, px = src
    X, Y = int(x*scale), int(y*scale)
    CW, CH = int(w*scale), int(h*scale)
    if CW < 1 or CH < 1:
        return False
    X = max(0, min(X, W-1)); Y = max(0, min(Y, H-1))
    CW = min(CW, W-X); CH = min(CH, H-Y)
    out = bytearray(CW*CH*4)
    for yy in range(CH):
        so = ((Y+yy)*W + X)*4
        out[yy*CW*4:(yy+1)*CW*4] = px[so:so+CW*4]
    if transparent:
        corners = [bytes(out[0:3]), bytes(out[(CW-1)*4:(CW-1)*4+3]),
                   bytes(out[(CH-1)*CW*4:(CH-1)*CW*4+3]), bytes(out[(CW*CH-1)*4:(CW*CH-1)*4+3])]
        for c in corners:
            for i in range(CW*CH):
                j = i*4
                if abs(out[j]-c[0])+abs(out[j+1]-c[1])+abs(out[j+2]-c[2]) < 32:
                    out[j+3] = 0
    Path(dst).write_bytes(encode_png(CW, CH, bytes(out)))
    return True


def collect_targets(tree):
    """收集需要裁切的矢量/图片节点。"""
    out = []

    def rec(n):
        t = n.get("t")
        has_img = False
        if t == "VECTOR":
            has_img = True
        if t == "RECTANGLE" and n.get("w", 0) > 6 and n.get("h", 0) > 6:
            # 大矩形通常是图片容器
            pass
        if has_img:
            out.append(n)
        for k in n.get("kids") or []:
            rec(k)

    rec(tree)
    return out


def emit(node, out, asset_map):
    t = node.get("t")
    kids = node.get("kids") or []
    nid = node.get("id")

    # 矢量节点：优先用 CSS 还原填充/描边（矢量路径无法用 CSS 精确表达，
    # 仅当尺寸很小（图标）且已裁切为图片时，才使用 <img>）。
    if t == "VECTOR":
        is_icon = (node.get("w") or 0) <= 64 and (node.get("h") or 0) <= 64
        if not (is_icon and nid in asset_map):
            fill = node.get("fill")
            stroke = node.get("stroke")
            if fill or stroke:
                st = [f"left:{node['x']}px", f"top:{node['y']}px",
                      f"width:{node['w']}px", f"height:{node['h']}px"]
                if fill:
                    st.append(f"background:{fill}")
                if stroke:
                    st.append(f"border:{node.get('sw') or 1}px solid {stroke}")
                    st.append("box-sizing:border-box")
                r = node.get("r")
                if isinstance(r, (int, float)) and r > 0:
                    st.append(f"border-radius:{r}px")
                sh = node.get("sh")
                if sh:
                    st.append(f"box-shadow:{sh['x']}px {sh['y']}px {sh['b']}px {sh['c']}")
                out.append(f'<div class="deco" style="{";".join(st)}"></div>')
            return

    if nid in asset_map:
        fn = asset_map[nid]
        out.append(f'<img class="asset" style="left:{node["x"]}px;top:{node["y"]}px;'
                   f'width:{node["w"]}px;height:{node["h"]}px" src="../assets/{fn}" alt="">')
        return

    # 图片填充的矩形：用裁切好的素材覆盖背景色
    if nid in IMG_MAP:
        fn = IMG_MAP[nid]
        out.append(f'<img class="asset" style="left:{node["x"]}px;top:{node["y"]}px;'
                   f'width:{node["w"]}px;height:{node["h"]}px" src="../assets/{fn}" alt="">')
        return

    if t == "TEXT":
        txt = (node.get("text") or "").strip()
        if not txt or (node.get("fs") or 0) < MIN_FS:
            return
        st = [f"left:{node['x']}px", f"top:{node['y']}px",
              f"font-size:{node.get('fs')}px", f"font-weight:{node.get('fw') or 400}",
              f"color:{node.get('fill') or '#000'}"]
        if node.get("lh"): st.append(f"line-height:{node['lh']}px")
        if node.get("ls"): st.append(f"letter-spacing:{node['ls']}px")
        if node.get("al"): st.append(f"text-align:{node.get('al')}")
        if node.get("ff"): st.append(f"font-family:'{node['ff']}',-apple-system,'PingFang SC',sans-serif")
        if node.get("al") == "CENTER" and node.get("w"):
            st.append(f"width:{node['w']}px")
        out.append(f'<div class="txt" style="{";".join(st)}">{esc(node.get("text") or "")}</div>')
        return

    if not kids:
        fill = node.get("fill"); stroke = node.get("stroke")
        if not fill and not stroke:
            return
        st = [f"left:{node['x']}px", f"top:{node['y']}px",
              f"width:{node['w']}px", f"height:{node['h']}px"]
        if fill: st.append(f"background:{fill}")
        if stroke:
            st.append(f"border:{node.get('sw') or 1}px solid {stroke}")
            st.append("box-sizing:border-box")
        r = node.get("r")
        if isinstance(r, (int, float)) and r > 0:
            st.append(f"border-radius:{r}px")
        elif isinstance(r, list) and len(r) == 4:
            st.append("border-radius:" + " ".join(f"{v}px" for v in r))
        sh = node.get("sh")
        if sh:
            st.append(f"box-shadow:{sh['x']}px {sh['y']}px {sh['b']}px {sh['c']}")
        out.append(f'<div class="deco" style="{";".join(st)}"></div>')
        return

    fill = node.get("fill"); stroke = node.get("stroke"); r = node.get("r"); sh = node.get("sh")
    has_visual = bool(fill or stroke or sh or (isinstance(r, (int, float)) and r > 0))
    if has_visual:
        # 背景/边框单独画成一个绝对定位的 deco（相对画板坐标），
        # box 本身只作为分组，避免嵌套改变子元素的定位基准。
        st = [f"left:{node['x']}px", f"top:{node['y']}px",
              f"width:{node['w']}px", f"height:{node['h']}px"]
        if fill: st.append(f"background:{fill}")
        if stroke:
            st.append(f"border:{node.get('sw') or 1}px solid {stroke}")
            st.append("box-sizing:border-box")
        if isinstance(r, (int, float)) and r > 0:
            st.append(f"border-radius:{r}px")
        elif isinstance(r, list) and len(r) == 4:
            st.append("border-radius:" + " ".join(f"{v}px" for v in r))
        if sh:
            st.append(f"box-shadow:{sh['x']}px {sh['y']}px {sh['b']}px {sh['c']}")
        out.append(f'<div class="deco" style="{";".join(st)}"></div>')
    if kids:
        out.append('<div class="box">')
        for k in kids: emit(k, out, asset_map)
        out.append("</div>")

STATUS = """<div class="statusbar">
<span class="sb-time">9:41</span>
<span class="sb-icons">
<svg width="17" height="11" viewBox="0 0 17 11"><rect x="0" y="7" width="3" height="4" rx="1" fill="#000"/><rect x="4.7" y="5" width="3" height="6" rx="1" fill="#000"/><rect x="9.4" y="2.6" width="3" height="8.4" rx="1" fill="#000"/><rect x="14.1" y="0" width="3" height="11" rx="1" fill="#000"/></svg>
<svg width="16" height="11" viewBox="0 0 16 11"><path d="M8 9.6a1.4 1.4 0 100 2.8 1.4 1.4 0 000-2.8zm0-3.8a3.8 3.8 0 00-2.7 1.1l1.3 1.3a1.9 1.9 0 012.8 0l1.3-1.3A3.8 3.8 0 008 5.8zm0-4a7.8 7.8 0 00-5.5 2.3l1.3 1.3a5.8 5.8 0 018.4 0l1.4-1.3A7.8 7.8 0 008 1.8z" fill="#000"/></svg>
<svg width="25" height="11" viewBox="0 0 25 11"><rect x="0.5" y="0.5" width="21" height="10" rx="2.8" fill="none" stroke="#000" stroke-opacity=".4"/><rect x="2" y="2" width="16" height="7" rx="1.4" fill="#000"/><path d="M23 3.6v3.8a2 2 0 000-3.8z" fill="#000" fill-opacity=".4"/></svg>
</span></div>"""


def clip_tree(node, page_w, page_h):
    """丢弃完全落在画板外的节点（部分画板含滚动溢出内容）。"""
    def visible(n):
        x = n.get("x") or 0
        y = n.get("y") or 0
        w = n.get("w") or 0
        h = n.get("h") or 0
        # 与画板有交集即保留
        return (x + w > -8 and x < page_w + 8 and
                y + h > -8 and y < page_h + 8)

    kids = node.get("kids") or []
    if kids:
        kept = []
        for k in kids:
            if visible(k):
                clip_tree(k, page_w, page_h)
                kept.append(k)
        node["kids"] = kept
    return node


def main():
    specs = json.loads(SPECS.read_text())
    pages = {}
    global IMG_MAP
    img_path = Path("screens/_struct/img_map.json")
    if img_path.exists():
        IMG_MAP = json.loads(img_path.read_text())
    amap_path = Path("screens/_struct/asset_map.json")
    global_asset_map = json.loads(amap_path.read_text()) if amap_path.exists() else {}

    for sid, spec in specs.items():
        key = spec["key"]
        tree = spec["tree"]
        asset_map = global_asset_map
        body = []
        tree = clip_tree(tree, spec["w"], spec["h"])
        # 画板底层背景
        if spec.get("fill"):
            body.append(f'<div class="deco" style="left:0;top:0;width:{spec["w"]}px;'
                        f'height:{spec["h"]}px;background:{spec["fill"]}"></div>')
        # 顶层子节点：若存在覆盖全画板的背景层（393x852 且带渐变），它才是真正可见背景，
        # 需放在画板底色之上、其余内容之下。
        kids = tree.get("kids") or []
        bg_layer = None
        for k in kids:
            if (k.get("w") or 0) >= (spec["w"] - 1) and (k.get("h") or 0) >= (spec["h"] - 1) \
                    and k.get("fill") and "gradient" in str(k.get("fill")):
                bg_layer = k
                break
        if bg_layer is not None:
            st = (f"left:{bg_layer['x']}px;top:{bg_layer['y']}px;"
                  f"width:{bg_layer['w']}px;height:{bg_layer['h']}px;"
                  f"background:{bg_layer['fill']}")
            body.append(f'<div class="deco" style="{st}"></div>')
        for k in kids:
            if k is bg_layer:
                continue
            emit(k, body, asset_map)
        pages[key] = {"sid": sid, "name": spec["name"], "w": spec["w"], "h": spec["h"],
                      "body": "".join(body)}

    # 生成单个 HTML
    html = ["<!DOCTYPE html>", '<html lang="zh-CN"><head><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            '<title>Easeit 易思 · 高保真交互原型</title>', "<style>",
            "*{box-sizing:border-box;margin:0;padding:0}",
            "body{background:#e9edf3;display:flex;gap:30px;align-items:flex-start;",
            "padding:26px;font-family:-apple-system,'PingFang SC',sans-serif;flex-wrap:wrap}",
            ".side{width:320px;color:#33415C}",
            ".side h1{font:600 24px/1.3 -apple-system;color:#042E5A;margin:8px 0 6px}",
            ".side p{font-size:13px;line-height:1.7;color:#4B5B74;margin:0 0 12px}",
            ".nav{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}",
            ".nav button{font:500 12px/1 -apple-system;padding:7px 11px;border-radius:999px;",
            "border:1px solid #D1D5DB;background:#fff;color:#345684;cursor:pointer}",
            ".nav button.on{background:#3081EC;border-color:#3081EC;color:#fff}",
            ".nav button:hover{border-color:#3081EC}",
            ".hint{font-size:12px;background:#fff;border:1px solid #E5E7EB;border-radius:10px;",
            "padding:12px;line-height:1.7;color:#4B5B74}",
            ".device{position:relative;width:393px;height:852px;background:#fff;",
            "border-radius:36px;box-shadow:0 22px 60px rgba(4,46,90,.26);overflow:hidden;",
            "border:8px solid #1a1a1e}",
            ".device::before{content:'';position:absolute;inset:0;border-radius:28px;",
            "box-shadow:inset 0 0 0 1px rgba(255,255,255,.1);pointer-events:none;z-index:70}",
            ".notch{position:absolute;top:0;left:50%;transform:translateX(-50%);width:150px;",
            "height:26px;background:#000;border-radius:0 0 16px 16px;z-index:60}",
            ".screen{position:absolute;inset:0;overflow:hidden;border-radius:28px}",
            ".page{position:absolute;inset:0;display:none;overflow:hidden}",
            ".page.on{display:block}",
            ".txt{position:absolute;white-space:pre-wrap;word-break:break-word;line-height:1.3}",
            ".deco{position:absolute}",
            # 分组容器：不改变子元素的定位基准（坐标一律相对画板），
            # 自身背景用伪元素绘制，避免嵌套绝对定位错位。
            ".box{position:static;display:block;width:0;height:0}",
            ".box>*{position:absolute}",
            ".asset{position:absolute;object-fit:fill;display:block}",
            ".statusbar{position:absolute;top:0;left:0;right:0;height:50px;z-index:50;",
            "display:flex;align-items:center;justify-content:space-between;padding:12px 24px 0;",
            "pointer-events:none}",
            ".sb-time{font:600 15px/1 -apple-system,sans-serif;color:#000}",
            ".sb-icons{display:flex;align-items:center;gap:5px}",
            ".hot{position:absolute;z-index:40;cursor:pointer;border-radius:8px;",
            "transition:background .15s}",
            ".hot:hover{background:rgba(48,129,236,.14);box-shadow:0 0 0 2px rgba(48,129,236,.5)}",
            ".hot::after{content:attr(data-label);position:absolute;left:50%;top:-22px;",
            "transform:translateX(-50%);font:500 10px/1 -apple-system;background:#042E5A;",
            "color:#fff;padding:4px 7px;border-radius:5px;opacity:0;transition:opacity .15s;",
            "white-space:nowrap;pointer-events:none}",
            ".hot:hover::after{opacity:1}",
            # 设计稿原图对照面板
            ".cmp{margin-top:18px;border-top:1px solid #d8e0ea;padding-top:14px}",
            ".cmp-h{font:600 13px/1 -apple-system;color:#42526b;margin-bottom:8px}",
            ".cmp-body{position:relative;width:196px;height:425px;margin:0 auto;",
            "border-radius:14px;overflow:hidden;background:#eef2f7;border:1px solid #d8e0ea}",
            ".cmp-body img{width:100%;height:100%;object-fit:contain;display:none}",
            ".cmp-body img.on{display:block}",
            ".cmp-note{position:absolute;inset:0;display:flex;align-items:center;",
            "justify-content:center;text-align:center;font:400 11px/1.6 -apple-system;",
            "color:#8494a8;padding:16px}",
            ".cmp-note.hide{display:none}",
            "</style></head><body>",
            '<aside class="side">',
            "<h1>Easeit 易思<br>高保真交互原型</h1>",
            "<p>直接由 Figma 文件 <b>ASD低高保真</b> 的真实节点树生成："
            "文本、坐标、颜色、圆角、阴影、图标素材全部来自设计稿。</p>",
            '<div class="nav" id="nav"></div>',
            '<div class="hint">',
            "<b>交互说明</b><br>",
            "· 蓝色虚线框是可点击热区，悬停显示跳转目标<br>",
            "· 点击热区在右侧手机内切换页面<br>",
            "· 完整流程：主页面 → 训练选择 → 自定义训练 → 练习界面 → 结算 → 评估报告 → 复盘 → 举一反三<br>",
            "· 实战链路：主页面 → 实战选择 → 实战界面 → 结算",
            "</div>",
            '<div class="cmp"><div class="cmp-h">设计稿原图对照</div>',
            '<div class="cmp-body"><img id="cmpImg" alt="设计稿原图">',
            '<div class="cmp-note" id="cmpNote">选择一个有原图参考的页面</div></div></div>',
            "</aside>",
            '<div class="device"><div class="notch"></div><div class="screen" id="screen">']

    for key, p in pages.items():
        html.append(f'<section class="page" id="p_{key}" data-key="{key}">')
        html.append(STATUS)
        html.append(p["body"])
        html.append("</section>")

    # 导航按钮 + JS
    order = ["home", "train_select", "custom_select1", "custom_select2", "live_select",
             "live_screen", "practice", "settlement", "report", "review",
             "review_suggest1", "review_suggest2", "transfer", "records"]
    html.append('<div class="toast" id="toast"></div></div></div>')
    html.append("<script>")
    html.append(f"const PAGES={json.dumps({k: {'name': v['name']} for k, v in pages.items()}, ensure_ascii=False)};")
    html.append(f"const ORDER={json.dumps(order, ensure_ascii=False)};")
    html.append(f"const NAV={json.dumps(NAV, ensure_ascii=False)};")
    # 设计稿原图（相对 screens/generated/ 的路径）
    html.append(f"const REF={json.dumps(REF_IMG, ensure_ascii=False)};")
    html.append("""
let cur='home';
const pages=[...document.querySelectorAll('.page')];
const nav=document.getElementById('nav');
const cmpImg=document.getElementById('cmpImg');
const cmpNote=document.getElementById('cmpNote');
ORDER.forEach(k=>{ if(!PAGES[k]) return;
  const b=document.createElement('button'); b.textContent=PAGES[k].name;
  b.dataset.k=k; b.onclick=()=>go(k); nav.appendChild(b); });
function go(k){
  if(!PAGES[k]) return;
  cur=k;
  pages.forEach(p=>p.classList.toggle('on', p.dataset.key===k));
  document.querySelectorAll('#nav button').forEach(b=>b.classList.toggle('on', b.dataset.k===k));
  const t=document.getElementById('toast'); t.textContent='→ '+PAGES[k].name;
  t.classList.add('show'); setTimeout(()=>t.classList.remove('show'),1200);
  if(REF[k]){ cmpImg.src=REF[k]; cmpImg.classList.add('on'); cmpNote.classList.add('hide'); }
  else { cmpImg.classList.remove('on'); cmpNote.classList.remove('hide'); }
}
document.getElementById('screen').addEventListener('click',e=>{
  const h=e.target.closest('.hot'); if(!h) return;
  e.stopPropagation(); go(h.dataset.go);
});
go('home');
</script>""")
    html.append("</body></html>")

    (OUT / "app.html").write_text("\n".join(html), encoding="utf-8")
    print("saved screens/generated/app.html", len("\n".join(html)), "bytes,", len(pages), "pages")


if __name__ == "__main__":
    main()
