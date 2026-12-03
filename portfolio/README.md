# Easeit 易思 · 毕业设计作品集（单页静态站）

一个无构建步骤、无框架依赖的静态作品集站点，用于展示毕业设计 **Easeit / 易思**——
面向轻度自闭谱系障碍（ASD）成人的日常必要社交模拟练习与沟通辅助工具。

## 本地预览

直接双击 `index.html` 即可（所有资源均为相对路径），或用任意静态服务器：

```bash
cd portfolio
python3 -m http.server 8080
# 打开 http://localhost:8080
```

## 目录结构

```
portfolio/
├── index.html          # 全部内容（语义化 HTML，内联 SVG 图标雪碧图）
├── styles.css          # 设计系统 + 响应式（CSS 变量 / clamp / Grid）
├── script.js           # 原生 JS：滚动揭示、灯箱、移动端导航、滚动高亮
├── assets/
│   ├── fonts/          # Poetsen One（@font-face）
│   ├── img/            # 线上真实运行截图 + 高保真对照图
│   ├── figma/          # Figma 原始节点渲染
│   ├── flow/           # 产品流程图（整体流程 PDF 渲染）
│   └── ppt/            # 答辩 PPT 关键页
└── preview/            # 站点整页截图（交付用）
```

## 技术说明

- 纯静态：`HTML + CSS + 原生 JS`，无 npm、无构建、可直接以静态文件托管。
- 设计令牌与 Figma 高保真稿一致：品牌蓝 `#3081EC`、强调黄 `#F0E487`、米色 `#FFF8D3`、
  面板 `#FFFDF2`、墨色 `#333333`、标签灰 `#857E44`。
- 响应式：桌面最大内容宽度 1200px，移动端（390px）单列排布；字号使用 `clamp()` 流体缩放。
- 灯箱：点击放大截图，支持 `Esc` 关闭、`←/→` 翻页、`Tab` 焦点循环、关闭后焦点归位。
- 滚动揭示动画基于 `IntersectionObserver`，并遵循 `prefers-reduced-motion`。
- 无障碍：语义化标签、每张图片均有 `alt`、可交互元素可键盘聚焦、
  黄底一律搭配深色文字以保证对比度。

## 验证脚本

`_verify.py` 使用系统 Chrome（Playwright `channel="chrome"`）在 1440px 与 390px 下渲染，
断言无 console 错误、无失败请求（本地资源全部 200），并导出各区块截图。

```bash
python3 _verify.py
```

## 相关链接

- 在线体验：https://121.4.18.225
- Figma 高保真原型：https://www.figma.com/design/9z8fa1Ht7mp0IsjbuB2z5I/ASD%E4%BD%8E%E9%AB%98%E4%BF%9D%E7%9C%9F?node-id=4017-11241
- 代码仓库：https://github.com/zmlnoemo/easeit
