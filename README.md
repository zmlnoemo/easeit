# Easeit 易思

> Unlock social, ease it!
> 面向轻度自闭谱系障碍（ASD）成人的日常必要社交模拟练习与沟通辅助工具
> A simulation & communication-assistance tool for adults with mild ASD.

---

## 一、项目简介 / Overview

**Easeit（易思）** 是一款面向 **轻度自闭谱系障碍（ASD）成人** 的社交能力训练工具。

区别于常见的 ASD 儿童干预产品，Easeit 瞄准的是 **已经步入社会、需要处理日常必要社交** 的轻度 ASD 成人。它把「社交」拆成三个可操作的动作：

| 阶段 | 产品模块 | 作用 |
|---|---|---|
| 考前预习 | **模拟对话 (Practice)** | 在真实社交前，用大模型驱动角色扮演，低风险试错 |
| 考中教习 | **实时辅助 (Assist)** | 真实社交进行中，语音识别对方话语，实时给出回应建议 |
| 考后复习 | **评估与针对练习 (Review / Report)** | 社交结束后生成复盘报告与薄弱项针对性练习 |

技术栈：**React 18 + TypeScript + Vite + TailwindCSS** 前端，**FastAPI + Uvicorn** 后端，大模型通过 SiliconFlow 的 OpenAI 兼容接口接入（角色扮演 / 实时辅助 / 报告生成分别使用不同模型与超时预算）。

产品定位的完整论述见 [`介绍报告.md`](介绍报告.md)。

---

## 二、目录结构 / Repository layout

```
easeit/
├── easeit-app/                  # 主应用 Main application
│   ├── src/                     #   前端源码 React + TS（核心代码）
│   │   ├── pages/               #     七个页面：Home / Setup / Train / Practice
│   │   │                        #     / Assist / Records / Report / Review
│   │   ├── components/          #     通用 UI 与 Figma 还原组件
│   │   ├── lib/                 #     voice.ts（语音）clips.ts（素材）
│   │   ├── state/               #     全局状态
│   │   └── data/                #     数据模型
│   ├── server/
│   │   ├── app/main.py          #   FastAPI 后端入口（LLM 调用 / 健康检查）
│   │   └── requirements.txt     #   Python 依赖
│   ├── tools/                   #   Figma 还原与视觉测量脚本（像素级比对）
│   ├── index.html  vite.config.ts  tailwind.config.js
│   ├── postcss.config.js  tsconfig.json  package.json
│
├── prototype/tools/              # 工程工具集 Engineering toolkit
│   ├── deploy.py                #   一键部署（scp 上传 + 远端安装 + 重启 + 自检）
│   ├── remote.py                #   SSH 远程执行 / 上传 / 下载
│   ├── verify_voice.py          #   真实浏览器语音功能验证
│   ├── verify_https.py          #   HTTPS / secure context 验证
│   ├── a11y_audit.py            #   无障碍审计
│   ├── e2e_prod.py              #   生产环境端到端流程测试
│   ├── measure_*.py crop_*.py   #   视觉测量与裁剪（Figma 像素级还原）
│   ├── figma_*.py               #   Figma 抓取 / 裁剪 / 对比
│   └── Caddyfile                #   反向代理 + 自动 HTTPS 配置
│
├── figma-ref/                    # Figma 权威参照 Reference specs
│   ├── ctx_cached_*.txt         #   ★ 各页面的精确坐标 / 尺寸 / 色值规格
│   ├── *.png                    #   设计稿与线上页面对照截图
│   └── MANIFEST.md              #   参照物索引
│
├── PRD.md  实现方案.md  设计规范.md  交互逻辑说明.md
├── 介绍报告.md  原型转上线方案调研.md
└── .env.example                 # 环境变量模板（真实密钥请放 .env，勿提交）
```

---

## 三、本地运行 / Running locally

### 3.1 前端 Frontend

```bash
cd easeit-app
npm install
npm run dev          # 开发服务器，默认 http://localhost:5173
npm run build        # 产物输出到 dist/
```

### 3.2 后端 Backend

后端需要一个大模型 API Key（SiliconFlow / OpenAI 兼容）。**密钥只从环境变量读取，绝不写入仓库。**

```bash
cd easeit-app/server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export EASEIT_API_KEY="<your-api-key>"
export EASEIT_API_BASE="https://api.siliconflow.cn/v1"   # 可选，默认即此值

python -m uvicorn app.main:app --port 8000
```

后端启动后可访问 `http://127.0.0.1:8000/api/health` 验证连通性。

> 仓库根目录提供了 [`.env.example`](.env.example)，可复制为 `.env` 后 `source .env` 使用。
> `.env` 已被 `.gitignore` 排除；`easeit-app/server/com.easeit.api.plist`（服务器 launchd 配置，内含明文密钥）
> **同样被排除**，仅保留在服务器与本机，**不会进入 git 历史**。

### 3.3 语音功能需要 HTTPS

浏览器的 `SpeechRecognition`（Web Speech API）**只在安全上下文下可用**：

- `http://localhost` 视为安全上下文，本地开发调试语音功能没问题；
- 部署到服务器后必须使用 **HTTPS**，否则麦克风与语音识别会被浏览器拒绝；
- 服务端已通过 Caddy 自动签发证书（IP 类型证书，`SAN` 含服务器 IP），
  相关验证脚本见 `prototype/tools/verify_https.py` 与 `prototype/tools/check_secure_context.py`。

---

## 四、部署 / Deployment

部署脚本位于 [`prototype/tools/deploy.py`](prototype/tools/deploy.py)，流程为：
构建前端 → 上传 `dist/` 与 `server/app/` → 远端解包 → 安装依赖 → 写入 `/etc/easeit/env` → 重启服务 → 加载 Caddy → 健康检查。

```bash
cd easeit-app && npm run build          # 先产出 dist/

export EASEIT_SSH_HOST="121.4.18.225"
export EASEIT_SSH_USER="root"
export EASEIT_SSH_PASSWORD="<server-password>"
export EASEIT_API_KEY="<your-api-key>"

python3 prototype/tools/deploy.py
```

> ⚠️ **密钥全部来自环境变量。** `deploy.py` 与 `remote.py` 中不再包含任何明文密码或 API Key，
> 缺失时会直接报错退出而不会静默使用空值。

辅助工具：

- `prototype/tools/remote.py` —— 在服务器上执行任意命令 / 上传下载文件
- `prototype/tools/deploy-hook.sh` —— 证书续期后的部署钩子
- `prototype/tools/easeit-acme-renew.service` / `.timer` —— Let's Encrypt 自动续期

---

## 五、Figma 还原说明 / Figma fidelity

本项目的前端由 Figma 设计稿 **像素级还原** 而来。还原的权威依据保存在 [`figma-ref/`](figma-ref/)：

- **`figma-ref/ctx_cached_*.txt`** —— 每个页面的**精确规格**：元素坐标、尺寸、间距、色值、字号、文案。
  这是判断「还原是否正确」的**唯一权威来源**，改样式前请先查这里的数值。
- **`figma-ref/*.png`** —— 设计稿截图与线上页面渲染截图，用于视觉比对。
- **`figma-ref/MANIFEST.md`** —— 参照物索引。
- **`figma-ref/page01_meta.txt`** —— 页面级元数据。

配套的测量与比对脚本在 `prototype/tools/`（`measure_*.py`、`crop_*.py`、`compare.py`）
和 `easeit-app/tools/`（`ref_*.py`、`ocr_*.py`）里，可自动完成截图 → 测量 → 与规格比对 → 输出差异报告。

---

## 六、文档 / Documents

| 文档 | 内容 |
|---|---|
| [`PRD.md`](PRD.md) | 产品需求文档 |
| [`实现方案.md`](实现方案.md) | 技术实现方案 |
| [`设计规范.md`](设计规范.md) | 视觉与交互设计规范 |
| [`交互逻辑说明.md`](交互逻辑说明.md) | 各模块交互逻辑与 Figma MCP 配置 |
| [`介绍报告.md`](介绍报告.md) | 产品介绍与定位论述 |
| [`原型转上线方案调研.md`](原型转上线方案调研.md) | 从原型到上线的方案调研 |

---

## 七、许可证 / License

课程项目，暂未指定开源许可证。
