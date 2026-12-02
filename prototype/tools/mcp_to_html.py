#!/usr/bin/env python3
"""把 Figma MCP 的 get_design_context 输出转成可直接截图的 HTML。

MCP 返回的是 React/JSX + Tailwind class。转换策略：
  - 抽出 const imgXxx = "url" 资源声明
  - 抽出组件函数体，JSX 属性 -> HTML 属性
  - 把 <img src={x}> 的资源替换成 <img src="url">
  - 用 Tailwind Play CDN 渲染（保证 inset-[%] 等任意值语法正确）
  - 外层按 Figma 画板尺寸套 device frame
"""
import re
import sys
import pathlib


def extract_assets(text):
    return dict(re.findall(r'const (img\w+)\s*=\s*"([^"]+)"', text))


def jsx_to_html(body, assets):
    out = []
    i = 0
    n = len(body)
    last_tag = "div"
    while i < n:
        ch = body[i]
        if body.startswith("{`", i):
            m = re.match(r'\{`url\("\$\{(img\w+)\}"\)`\}', body[i:])
            if m:
                out.append(assets.get(m.group(1), ""))
                i += m.end()
                continue
        if body.startswith("{{", i):
            end = _match_brace(body, i + 1)
            if end > 0:
                decl = body[i + 2:end].strip()
                # 模板字符串里的资源变量 ${imgX} -> 实际 URL
                decl = re.sub(r'\$\{\s*(img\w+)\s*\}',
                              lambda m: assets.get(m.group(1), ""), decl)
                decl = decl.replace("`", "").replace('"', "")
                # JSX 驼峰属性名 -> CSS kebab-case
                decl = re.sub(r'\bmaskImage\b', 'mask-image', decl)
                decl = re.sub(r'\bWebkitMaskImage\b', '-webkit-mask-image', decl)
                # 前面已经逐字输出了 "style="，这里去掉避免变成 style=style=
                if len(out) >= 6 and "".join(out[-6:]) == "style=":
                    del out[-6:]
                out.append('style="' + decl + '"')
                i = end + 1
                continue
        if body.startswith("{img", i):
            m = re.match(r'\{(img\w+)\}', body[i:])
            if m:
                out.append(assets.get(m.group(1), ""))
                i += m.end()
                continue
        if body.startswith("{`", i):
            # 文本节点里的模板字符串 {`文本`} -> 纯文本
            end = body.find("`}", i)
            if end > 0:
                out.append(body[i + 2:end])
                i = end + 2
                continue
        if body.startswith("className=", i):
            m = re.match(r'className="([^"]*)"', body[i:])
            if m:
                out.append('class="' + m.group(1) + '"')
                i += m.end()
                continue
        if body.startswith("data-node-id=", i):
            m = re.match(r'data-node-id="([^"]*)"', body[i:])
            if m:
                out.append('data-node-id="' + m.group(1) + '"')
                i += m.end()
                continue
        if body.startswith("data-name=", i):
            m = re.match(r'data-name="([^"]*)"', body[i:])
            if m:
                out.append('data-name="' + m.group(1) + '"')
                i += m.end()
                continue
        if body.startswith("alt=", i):
            m = re.match(r'alt="([^"]*)"', body[i:])
            if m:
                out.append('alt="' + m.group(1) + '"')
                i += m.end()
                continue
        if body.startswith("src=", i):
            m = re.match(r'src=\{?(img\w+)\}?', body[i:])
            if m:
                out.append('src="' + assets.get(m.group(1), "") + '"')
                i += m.end()
                continue
        if body.startswith("/>", i):
            # JSX 自闭合标签 <div ... /> 在 HTML 中不合法，必须补成 <div ...></div>，
            # 否则浏览器会把后续兄弟节点错误地嵌套进去（定位坐标系全错）。
            tag = last_tag or "div"
            out.append(f"></{tag}>")
            i += 2
            continue
        if body.startswith("<", i) and not body.startswith("</", i):
            m = re.match(r'<(\w+)', body[i:])
            if m:
                last_tag = m.group(1)
            out.append(body[i])
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _match_brace(text, start):
    """从 text[start] == '{' 开始，返回匹配的 '}' 下标。
    正确跳过 JS 字符串、模板字符串（含 ${} 插值）、行注释、块注释。"""
    depth = 0
    i = start
    n = len(text)
    while i < n:
        c = text[i]
        if c in "'\"":
            q = c
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == q:
                    break
                i += 1
            i += 1
            continue
        if c == "`":
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == "`":
                    break
                if text[i] == "$" and i + 1 < n and text[i + 1] == "{":
                    i = _match_brace(text, i + 1) + 1
                    continue
                i += 1
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i = text.find("*/", i + 2)
            i = (i + 2) if i >= 0 else n
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def find_component(text):
    """取所有 function 定义中 body 最长的那个（通常是顶层画板）。"""
    best = ("", "", 0)
    for m in re.finditer(r'function\s+(\w+)\s*\([^)]*\)\s*\{', text):
        end = _match_brace(text, m.end() - 1)
        if end < 0:
            continue
        body = text[m.end():end]
        if len(body) > best[2]:
            best = (body, text[m.start():m.end()], len(body))
    return best[0], best[1]


def build(text, width=390, height=844, bg="#F7F9FC"):
    assets = extract_assets(text)
    body, head = find_component(text)

    # 提取所有子组件定义，做内联展开
    comps = {}
    for m in re.finditer(r'function\s+(\w+)\s*\([^)]*\)\s*\{', text):
        end = _match_brace(text, m.end() - 1)
        if end < 0:
            continue
        comps[m.group(1)] = text[m.end():end]

    def expand(s, depth=0):
        if depth > 6:
            return s
        # <ComponentName class="..."> ... </ComponentName>  -> 展开为 div
        for name, cbody in comps.items():
            pat = re.compile(r'<' + re.escape(name) + r'\b([^>]*?)(/>|>(.*?)</' + re.escape(name) + r'>)', re.S)
            def rep(m):
                attrs = m.group(1) or ""
                inner = m.group(3) or ""
                cm = re.search(r'class="([^"]*)"', attrs)
                cls = (cm.group(1) + " ") if cm else ""
                return '<div class="' + cls.rstrip() + '">' + expand(inner, depth + 1) + '</div>'
            s = pat.sub(rep, s)
        return s

    body = expand(body)
    html_body = jsx_to_html(body, assets)
    # 去掉 JSX 残留的 "return (" / ");"
    html_body = re.sub(r"^\s*return\s*\(", "", html_body).strip()
    html_body = re.sub(r"\)\s*;?\s*$", "", html_body).strip()

    # Tailwind CDN 对 from/to 任意值(尤其带逗号的 rgba)解析不可靠，
    # 这里把 bg-gradient-to-b + from-* + to-* 改写成显式 CSS linear-gradient。
    def grad_repl(m):
        cls = m.group(1)
        fm = re.search(r'from-\[([^\]]+)\]', cls)
        tm = re.search(r'to-\[([^\]]+)\]', cls)
        if not fm or not tm:
            return m.group(0)
        frm, to = fm.group(1), tm.group(1)
        rest = re.sub(r'\s*(bg-gradient-to-b|from-\[[^\]]+\]|to-\[[^\]]+\])', '', cls)
        style = f"background-image:linear-gradient(to bottom,{frm},{to});"
        return f'class="{rest.strip()}" style="{style}"'

    html_body = re.sub(
        r'class="([^"]*bg-gradient-to-b[^"]*)"',
        grad_repl, html_body)

    # Figma 内部字体标识 -> 真实 font-family + weight
    # 例: font-['PingFang_SC:Regular'] -> font-family:'PingFang SC'; font-weight:400
    FONT_MAP = {
        "PingFang_SC:Regular": ("PingFang SC", 400),
        "PingFang_SC:Medium": ("PingFang SC", 500),
        "PingFang_SC:Semibold": ("PingFang SC", 600),
        "PingFang_SC:Bold": ("PingFang SC", 700),
        "PingFang_SC:Light": ("PingFang SC", 300),
        "Playfair_Display:Regular": ("Playfair Display", 400),
        "Playfair_Display:Medium": ("Playfair Display", 500),
        "Playfair_Display:Bold": ("Playfair Display", 700),
        "Playfair_Display:SemiBold": ("Playfair Display", 600),
        "Inter:Regular": ("Inter", 400),
        "Inter:Medium": ("Inter", 500),
        "Inter:Bold": ("Inter", 700),
        "Inter:SemiBold": ("Inter", 600),
    }

    def font_repl(m):
        raw = m.group(1)
        if raw in FONT_MAP:
            fam, wt = FONT_MAP[raw]
        else:
            # 未知：去下划线当空格，去掉样式后缀
            fam = raw.split(":")[0].replace("_", " ")
            wt = 400
        return f'class="{m.group(0)[6:-1]}" style="font-family:\'{fam}\';font-weight:{wt};"'

    # font-['X'] -> style="font-family:...;font-weight:..."
    def font_repl(m):
        cls = m.group(1)
        raw = re.search(r"font-\['([^']+)'\]", cls).group(1)
        fam, wt = FONT_MAP.get(raw, (raw.split(":")[0].replace("_", " "), 400))
        rest = cls.replace("font-['" + raw + "']", "").strip()
        return ('class="' + rest + '" '
                + 'style="font-family:\'' + fam + '\';font-weight:' + str(wt) + ';"')

    html_body = re.sub(
        r'class="([^"]*font-\[\'[^\']+\'\][^"]*)"',
        font_repl, html_body)

    # Tailwind CDN 不支持 mask-position-[..] / mask-size-[..] 任意值语法，
    # 直接把这两个属性解析后写进 inline style（不依赖运行时 JS）。
    def mask_util_repl(m):
        cls = m.group(1)
        extra = []
        for prop in ("position", "size", "origin", "repeat"):
            mm = re.search(r'mask-' + prop + r'-\[([^\]]+)\]', cls)
            if mm:
                val = mm[1].replace('_', ' ')
                extra.append("mask-%s:%s;" % (prop, val))
                extra.append("-webkit-mask-%s:%s;" % (prop, val))
        if not extra:
            return m.group(0)
        if 'style="' in cls:
            return m.group(0)  # 已有 style（mask-image），单独处理
        return 'class="%s" style="%s"' % (cls, "".join(extra))

    html_body = re.sub(r'class="([^"]*mask-(?:position|size|origin)-\[[^\]]+\][^"]*)"',
                       mask_util_repl, html_body)

    # 带 style 的 mask 元素：把 mask 工具类补进已有 style
    def merge_mask_style(m):
        cls, style = m.group(1), m.group(2)
        extra = []
        for prop in ("position", "size", "origin", "repeat"):
            mm = re.search(r'mask-' + prop + r'-\[([^\]]+)\]', cls)
            if mm:
                val = mm[1].replace('_', ' ')
                extra.append("mask-%s:%s;" % (prop, val))
                extra.append("-webkit-mask-%s:%s;" % (prop, val))
        if not extra:
            return m.group(0)
        return 'class="%s" style="%s%s"' % (cls, style, "".join(extra))

    html_body = re.sub(
        r'class="([^"]*mask-(?:position|size|origin)-\[[^\]]+\][^"]*)" style="([^"]*)"',
        merge_mask_style, html_body)

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<script src="https://cdn.tailwindcss.com"></script>
<style>
  html,body {{ margin:0; padding:0; background:#fff; }}
  #frame {{ position:relative; width:{width}px; height:{height}px; overflow:hidden; background:#fff; }}
  #frame * {{ box-sizing:border-box; }}

  /* Figma 专有 mask 语义，Tailwind 无对应实现，必须手工补齐。
     注意：mask-composite 只在"同一元素有多层 mask-image"时才有意义。
     Figma 输出里多数带 mask 的节点只有一层 mask-image，若强行 intersect，
     Chrome 会把元素裁成空白（在 iframe 缩放场景下表现为黑块）。
     故此处一律降级为 source-over，只保留 mask-type / clip / repeat 语义。 */
  .mask-alpha {{ -webkit-mask-type:alpha; mask-type:alpha; }}
  .mask-luminance {{ -webkit-mask-type:luminance; mask-type:luminance; }}
  .mask-intersect {{ -webkit-mask-composite:source-over; mask-composite:source-over; }}
  .mask-add {{ -webkit-mask-composite:source-over; mask-composite:source-over; }}
  .mask-subtract {{ -webkit-mask-composite:source-over; mask-composite:source-over; }}
  .mask-no-clip {{ -webkit-mask-clip:no-clip; mask-clip:no-clip; }}
  .mask-no-repeat {{ -webkit-mask-repeat:no-repeat; mask-repeat:no-repeat; }}
  .mask-repeat {{ -webkit-mask-repeat:repeat; mask-repeat:repeat; }}

  /* ---- 交互热区：由 mcp_skin.js 在运行时按文本内容定位并绑定 ---- */
  .mcp-hit {{ cursor:pointer; position:relative; }}
  .mcp-hit::after {{
    content:''; position:absolute; inset:-6px; border-radius:10px;
    background:rgba(48,129,236,.28); opacity:0; transition:opacity .15s;
    pointer-events:none; z-index:9999;
  }}
  .mcp-hit:hover::after {{ opacity:1; }}
  .mcp-hit:active::after {{ opacity:.55; }}
</style>

</head>
<body>
<div id="frame">
{html_body}
</div>
<script src="../../mcp_skin.js"></script>
</body></html>"""


if __name__ == "__main__":
    src = pathlib.Path(sys.argv[1])
    dst = pathlib.Path(sys.argv[2])
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 393
    h = int(sys.argv[4]) if len(sys.argv) > 4 else 852
    text = src.read_text()
    dst.write_text(build(text, w, h), encoding="utf-8")
    print(f"{dst} written ({len(text)} src chars)")
