# Figma 设计稿提取工具链

把 Figma「ASD低高保真」设计稿读进工程侧的一套脚本：抓取节点树、提取规格、导出素材、编译页面、做像素级比对。

设计稿 File Key：`9z8fa1Ht7mp0IsjbuB2z5I`

---

## 两条提取路径

| 路径 | 原理 | 脚本 | 适用 |
|---|---|---|---|
| **REST API + 自研节点编译器**（主路径） | 单次拉取全量节点树 → 解析样式 → 编译为绝对定位 DOM | `fetch_file.py` → `parse_main.py` → `crop_assets.py` → `build_app.py` | 不依赖任何外部服务，可离线复现 |
| **Figma MCP**（辅助路径） | 通过 MCP 读取节点上下文与截图 | `figma_mcp.py`、`mcp_to_html.py` | 需要快速取某一屏的上下文时 |

REST 路径是保真度基准；MCP 路径用于补齐缺失画板与快速比对。

---

## 脚本

| 文件 | 作用 |
|---|---|
| `figma_mcp.py` | MCP 客户端封装：`whoami` / `screenshot` / `context` / `vars` / `tools` |
| `figma_oauth_cursor.py` | 完整 OAuth 流程：DCR → PKCE → 自动续期开页 → 换 token → 落盘 |
| `mcp_to_html.py` | MCP 输出的 JSX+Tailwind → 可直接截图的 HTML（含 6 类修正） |
| `migrate_all_mcp.py` | 批量迁移全部画板，支持断点续跑 |
| `verify_all_mcp.py` | 全量保真度回归（MCP 产物 vs 官方基准 vs 现有实现） |
| `verify_all.py` | 批量保真度比对（8 个页面） |
| `ab_compare.py` | 单屏三方像素级 A/B 对比（官方基准 / MCP / 现有实现） |
| `build_gallery.py` | 生成三栏对照画廊页 |
| `rebuild_mcp_screen.py` | 单屏一键重建 |
| `offline_ref.py` | 从缓存节点树生成离线基准图（不依赖 Figma API） |
| `crop_assets.py` / `crop_images.py` | 2x 导出图按坐标裁切素材，角点采样生成透明底 |

---

## 用法

```bash
cd prototype

# 单屏重建
python3 tools/rebuild_mcp_screen.py 1273:1703 评估报告_1273_1703

# 批量迁移（断点续跑）
python3 tools/migrate_all_mcp.py

# 全量保真度回归
python3 tools/verify_all_mcp.py

# 生成对照画廊
python3 tools/build_gallery.py
```

---

## 转换器的 6 类修正

MCP 输出的 React/JSX 不能直接当 HTML 用，必须处理：

| # | 问题 | 修正 |
|---|---|---|
| 1 | JSX 自闭合标签 `<div />` | 补成 `<div></div>`，否则后续兄弟节点被错误嵌套 |
| 2 | `bg-gradient-to-b` + `from/to-[rgba(...)]` | 改写为显式 `linear-gradient` |
| 3 | `font-['PingFang_SC:Regular']` | 映射为 `font-family:'PingFang SC'; font-weight:400` |
| 4 | `style={{...}}` 产出 `style=style=` | 去掉重复前缀 |
| 5 | `mask-alpha` / `mask-intersect` / `mask-no-clip` / `mask-no-repeat` | 手写 CSS 补齐 Tailwind 缺失的语义 |
| 6 | `mask-position-[163px_163px]` / `mask-size-[822px_822px]` | 解析后写入 inline style |

---

## 已知限制

- **速率限制**：Figma 的读接口有调用配额，Starter 套餐约 20 次/月；配额耗尽时用离线基准图路径兜底
- **剩余差异**：放射图多层扇形叠加（含 opacity 与 z 序）在浏览器与 Figma 渲染间有细微差异，约占总差异的 10%
- **字体**：`PingFang SC` 依赖系统安装；`Playfair Display` 需自行引入 webfont

---

## 凭据

MCP 授权信息落盘于 `~/.cursor/mcp-figma-auth.json`（`chmod 600`），已在 `.gitignore` 中排除。
