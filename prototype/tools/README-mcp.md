# Figma MCP 工具链

用 Figma 官方 MCP Server 把设计稿转成高保真前端代码的完整管线。

## 现状

| 项 | 状态 |
| --- | --- |
| OAuth | ✅ 已打通，token 有效期 90 天，带 refresh_token |
| 工具 | ✅ 47 个全部在线 |
| 身份 | `zml` / `487522602@qq.com` |
| 已迁移画板 | 8 / 18（其余 10 屏待 MCP 配额恢复） |
| 平均保真度 | **82.76%**（现有原型 53.84%，提升 +28.91pp） |

## 文件

| 文件 | 作用 |
| --- | --- |
| `figma_oauth_cursor.py` | 完整 OAuth：DCR → PKCE → 自动续期开页 → 换 token → 落盘 |
| `figma_mcp.py` | MCP 客户端封装（`whoami` / `screenshot` / `context` / `vars` / `tools`） |
| `mcp_to_html.py` | MCP 的 JSX+Tailwind 输出 → 可直接截图的 HTML（含 6 类修正） |
| `migrate_all_mcp.py` | **批量迁移全部画板，支持断点续跑** |
| `verify_all_mcp.py` | 全量保真度回归（MCP vs 官方基准 vs 现有原型） |
| `ab_compare.py` | 单屏三方像素级 A/B 对比 |
| `build_gallery.py` | 生成三栏对照画廊页 |
| `rebuild_mcp_screen.py` | 单屏一键重建 |

## 用法

```bash
cd prototype

# 单屏重建
python3 tools/rebuild_mcp_screen.py 1273:1703 评估报告_1273_1703

# 批量迁移（断点续跑，配额恢复后直接重跑）
python3 tools/migrate_all_mcp.py

# 全量回归
python3 tools/verify_all_mcp.py

# 生成对照画廊
python3 tools/build_gallery.py && open screens/compare_gallery.html
```

## 转换器的 6 类修正

MCP 输出的 React/JSX 不能直接当 HTML 用，必须处理：

| # | 问题 | 修正 |
| --- | --- | --- |
| 1 | JSX 自闭合标签 `<div />` | 补成 `<div></div>`，否则后续兄弟节点被错误嵌套 |
| 2 | `bg-gradient-to-b` + `from/to-[rgba(...)]` | 改写为显式 `linear-gradient` |
| 3 | `font-['PingFang_SC:Regular']` | 映射为 `font-family:'PingFang SC'; font-weight:400` |
| 4 | `style={{...}}` 产出 `style=style=` | 去掉重复前缀 |
| 5 | `mask-alpha` / `mask-intersect` / `mask-no-clip` / `mask-no-repeat` | 手写 CSS 补齐 Tailwind 缺失的语义 |
| 6 | `mask-position-[163px_163px]` / `mask-size-[822px_822px]` | 解析后写入 inline style |

## 已知限制

- **MCP 速率限制**：Starter 套餐约 20 次工具调用后触顶，每屏需 2 次（`get_screenshot` + `get_design_context`）
- **剩余差异**：放射图多层扇形叠加（含 opacity 与 z 序）在浏览器与 Figma 渲染间有细微差异，约占总差异的 10%
- **字体**：`PingFang SC` 依赖系统安装；`Playfair Display` 需自行引入 webfont

## 凭据

`~/.cursor/mcp-figma-auth.json`（`chmod 600`），项目侧配置 `.cursor/mcp.json`。
