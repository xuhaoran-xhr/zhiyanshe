# 纸研社

纸研社是一个本地优先的学术写作桌面应用，包含 Electron/Vue 前端、Python FastAPI 本地 sidecar，以及可选的远程账号授权服务。功能覆盖论文写作、降 AI 检测、降查重率、学术润色、智能纠错、历史记录、模型配置、提示词、知识库和 Skills。

## 技术栈

- 桌面壳：Electron
- 前端：Vue 3 + Vite + TypeScript + Pinia + Vue Router
- 本地后端：FastAPI + Python 业务模块
- 授权服务：FastAPI + SQLite
- 打包：PyInstaller + electron-builder

## 本地开发

安装 Python 依赖：

```bash
pip install -r requirements.txt
```

安装前端依赖：

```bash
npm --prefix webui install
npm --prefix electron install
```

启动前端开发服务：

```bash
npm --prefix webui run dev
```

启动本地后端：

```bash
python -m backend.server --port 7621
```

启动 Electron 开发模式：

```bash
npm --prefix electron run start:dev
```

## 授权服务

授权服务位于 `auth_service/`，部署前请复制 `.env.example` 并设置真实管理员密码。不要把真实 `.env`、SQLite 数据库、服务器密码或任何 API Key 提交到仓库。

```bash
pip install -r auth_service/requirements.txt
python -m auth_service.app --host 0.0.0.0 --port 8088
```

## 打包

先构建前端：

```bash
npm --prefix webui run build
```

再按项目脚本构建 Python sidecar 和 Electron 安装包：

```bash
python build_electron_installer.py
```

生成的 `build/`、`dist/`、`release/` 不应提交到 Git 仓库。

## 开源前注意

以下文件和目录包含本地状态、密钥、历史或构建产物，不应提交：

- `config.enc`
- `history.json`
- `usage_events.jsonl`
- `.env`
- `*.db` / `*.sqlite`
- `build/`
- `dist/`
- `release/`
- `webui/dist/`
- `node_modules/`

如果这些文件已经被提交过，请先从 Git 历史中移除并轮换相关密钥。

## License

见 [LICENSE](LICENSE)。
