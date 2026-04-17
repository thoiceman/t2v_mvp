# T2V MVP - 文本到视频分镜生成引擎

T2V MVP 是一个基于前后端分离架构和异步任务队列的T2V最小实践。本项目实现了一个完整的业务闭环：从用户输入简单想法（文本），通过大语言模型（LLM）进行剧本和分镜提示词扩写，最终调用视频生成大模型（T2V）异步生成视频。

---

## 🏗 架构与技术栈

### 后端 (Backend)
* **核心框架**: FastAPI (Python 3.10)
* **数据库**: PostgreSQL (生产) / SQLite (本地开发), 基于 SQLAlchemy 的异步 ORM (Asyncpg)。本地开发默认使用 `test.db`。可以通过 `.env` 文件配置 `DATABASE_URL` 来指定其他数据库文件。
* **异步任务队列**: Celery, 结合 Redis 作为 Broker 和 Backend (在轻量级开发中支持回退到本地 SQLite)
* **AI 引擎对接**: LangChain 框架, 阿里云 DashScope API
  * *文本模型*: Qwen-max 用于剧本专业扩写
  * *视频模型*: Wan2.2-t2v-turbo 用于文本转视频生成

### 前端 (Frontend)
* **核心框架**: React 19 + Vite + TypeScript
* **状态管理**: Zustand (集成 LocalStorage 持久化存储生成历史)
* **UI 样式**: Tailwind CSS 4 + Lucide React 图标库
* **网络请求**: Axios, 内置智能轮询机制实时查询后端异步任务的生成状态，以实现“不间断”的任务状态更新。

### 部署 (Infrastructure)
* **容器化**: Docker, Docker Compose
* **网关与反向代理**: Nginx (托管前端静态资源并代理 API 请求，彻底解决跨域问题)

---

## 🚀 快速启动 (生产/服务器部署)

本项目已配置好完整的 Docker Compose 编排，支持一键部署到服务器：

1. **配置环境变量**
   在项目根目录复制一份环境变量文件，并填入你的大模型 API Key：
   ```bash
   cp .env.example .env
   # 使用文本编辑器修改 .env，填入 QWEN_API_KEY 和 WANX_API_KEY
   ```

2. **一键启动所有服务**
   ```bash
   docker-compose up -d --build
   ```
   *(注：Docker Compose 会自动拉起 Web 服务、Celery Worker、PostgreSQL 数据库、Redis 缓存以及 Nginx 前端容器，并在首次启动时自动执行 `init_db.py` 初始化数据库表结构。)*

3. **访问服务**
   * 前端交互页面: [http://localhost:81](http://localhost:81) (或 `http://你的服务器IP:81`)
   * 后端 API 文档: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 💻 本地开发指南

### 1. 后端开发
本项目使用 Conda 管理 Python 虚拟环境：

```bash
# 1. 创建并激活环境
conda env create -f environment.yml
conda activate t2v_mvp

# 2. 初始化本地 SQLite 数据库 (用于无 Docker 依赖的快速开发)
python init_db.py

# 3. 启动 FastAPI Web 服务
uvicorn app.main:app --reload --port 8000

# 4. (新开一个终端) 启动 Celery Worker 处理异步视频生成任务
# (本地未启动 Redis 时，会自动使用根目录的 celery_broker.sqlite)
celery -A app.worker worker --loglevel=info
```

### 2. 前端开发
前端项目位于 `frontend` 目录：

```bash
cd frontend
npm install
npm run dev
```
前端开发服务器默认运行在 `http://localhost:5173`。Vite 已配置了代理，所有 `/api` 开头的请求会自动转发至本地后端的 `8000` 端口。

---

## 📂 核心项目结构

```text
.
├── app/                    # FastAPI 后端应用代码
│   ├── main.py             # FastAPI 实例初始化与全局中间件配置
│   ├── config.py           # Pydantic Settings 环境与应用配置
│   ├── database.py         # SQLAlchemy 异步引擎和 Session 连接
│   ├── models/             # 数据库 ORM 实体模型 (Task 等)
│   ├── routers/            # 核心 API 路由 (AI 生成、状态轮询、健康检查)
│   ├── schemas/            # Pydantic 接口请求与响应的数据验证模型
│   ├── services/           # 核心业务逻辑 (AI API 调用、提示词构建等)
│   └── worker.py           # Celery 实例配置与任务注册
├── frontend/               # React 前端代码
│   ├── src/
│   │   ├── components/     # UI 交互组件 (VideoGenerator 等)
│   │   ├── services/       # 封装的 API 请求层与 Axios 拦截器
│   │   └── store/          # Zustand 全局状态管理
│   ├── nginx.conf          # 生产环境 Nginx 反向代理配置
│   └── Dockerfile          # 前端生产环境构建镜像
├── init_db.py              # 自动化建表脚本
├── docker-compose.yml      # 全栈容器编排配置文件
├── environment.yml         # Conda 环境依赖描述
└── requirements.txt        # Python 核心依赖清单
