# T2V MVP - T2V 前端项目

基于 React + Vite 构建的 Text-to-Video (T2V) 前端交互界面，完整对接了后端的 AI 视频生成大模型接口。

## 技术栈
- **框架**: React 18, Vite, TypeScript
- **样式**: Tailwind CSS (v4), lucide-react (图标)
- **请求处理**: Axios (配置拦截器与超时重试)
- **状态管理**: Zustand (集成 localStorage 缓存)
- **代码规范**: ESLint, Prettier, Husky

## 项目结构
```text
src/
├── components/       # 业务组件与 UI 组件
│   └── VideoGenerator.tsx  # 核心生成交互面板
├── services/         # HTTP 请求封装与 API 定义
│   ├── http.ts       # Axios 实例与拦截器配置
│   └── api.ts        # 对应后端 ai_generation.py 的接口声明
├── store/            # 状态管理
│   └── useAppStore.ts# 基于 Zustand 的本地缓存状态
├── index.css         # Tailwind 全局样式
├── App.tsx           # 根组件
└── main.tsx          # 入口文件
```

## 安装与启动

1. 安装依赖
```bash
npm install
```

2. 启动本地开发服务器
```bash
npm run dev
```
> 注意：项目在 `vite.config.ts` 中配置了反向代理，所有发往 `/api/*` 的请求会自动转发到后端的 `http://localhost:8001`。请确保启动前端前，后端的 FastAPI 服务已经在运行。

3. 生产构建
```bash
npm run build
```
> 构建产物将输出在 `dist/` 目录，可直接部署至 Nginx 或任何静态服务器。

## 接口对接对照表

前端服务 `src/services/api.ts` 完全对照后端的 `app/routers/ai_generation.py` 实现：

| 功能 | 前端方法 | 后端路由 | 描述 |
| :--- | :--- | :--- | :--- |
| **剧本扩写** | `expandScript` | `POST /api/v1/ai/expand_script` | 将用户短语扩写为详细分镜 Prompt |
| **生成视频** | `generateVideo` | `POST /api/v1/ai/generate_video` | 异步提交视频生成任务，返回 Task ID |
| **查询进度** | `getTaskStatus` | `GET /api/v1/ai/tasks/{task_id}` | 轮询任务状态（pending/processing/completed/failed） |

## 环境变量配置

在根目录创建 `.env` 文件（生产环境使用 `.env.production`）：

```env
# API 请求的基础路径，本地开发由于配置了 Vite Proxy，可省略或设置为 /api/v1
VITE_API_BASE_URL=/api/v1
```

## 常见坑与排障指南

1. **接口报 404 或 CORS 跨域错误**：
   - 检查 `vite.config.ts` 中的 `proxy` 配置的端口是否与您后端的 FastAPI 端口（默认 8001）一致。
   - 检查请求路径是否包含 `/api/v1` 前缀。

2. **视频生成一直处于“处理中”状态**：
   - 这通常是因为后端的 Celery Worker 没有正常处理轮询逻辑，或者阿里云 API 调用失败且未能正确回调。请检查后端日志。

3. **生成的视频无法播放**：
   - 通义万相 API 返回的通常是 MP4 格式链接。如果跨域，前端 `<video>` 标签可能无法加载。生产环境建议后端实现 OSS 转存，返回自有域名的视频链接。
