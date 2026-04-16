# 分镜到分段视频工作流实现方案 (Implementation of Storyboard Workflow)

## 1. 方案评估 (Evaluation)
该方案非常专业且具有极高的落地价值，主要优势在于：
- **可控性高**：通过将“不可控”的视频生成后移至关键帧（T2I）之后，建立了“人审闸门”，大幅降低了生成成本和废片率。
- **风格一致性**：引入 `Style Pack` 概念，从底层解决了 AI 视频常见的每镜风格漂移问题。
- **结构化资产**：以分镜 JSON 作为“唯一真源”，为后续的重试、多供应商适配和版本管理打下了坚实基础。

## 2. 当前状态分析 (Current State Analysis)
- **现状**：目前项目仅支持简单的 T2V（文生视频）流程，使用通义万相 `wan2.2-t2v-turbo` 模型。
- **局限**：缺乏分镜拆解、关键帧审核、多段合成功能，且提示词生成相对简单。
- **架构**：基于 FastAPI + Celery + Redis/SQLite，具备良好的异步扩展基础。

## 3. 拟进行的更改 (Proposed Changes)

### A. 数据库与数据结构 (Backend Models)
- **文件**: [task.py](file:///Users/thomas/Desktop/copy_text_to_video/t2v_mvp/app/models/task.py)
- **变更**: 在 `GenerationTask` 中增加 `parent_id` 或在 `result` 中存储分镜 JSON 结构。
- **新增**: 创建 [storyboard.py](file:///Users/thomas/Desktop/copy_text_to_video/t2v_mvp/app/schemas/storyboard.py) 定义 Pydantic 模型，包含 `Shot`, `StylePack`, `Storyboard` 等结构。

### B. AI 服务层 (AI Services)
- **文件**: [ai_service.py](file:///Users/thomas/Desktop/copy_text_to_video/t2v_mvp/app/services/ai_service.py)
- **变更**:
    - **分镜拆解**: 新增 `generate_storyboard_json` 函数，使用 LLM 将散文案拆分为结构化 JSON。
    - **提示词拼接**: 实现 `Style Pack` 注入逻辑，自动组合全局风格词与镜头局部描述。
    - **T2I/I2V 适配**: 新增调用 DashScope T2I (关键帧) 和 I2V (图生视频) 的接口。

### C. 异步任务编排 (Worker Tasks)
- **文件**: [worker.py](file:///Users/thomas/Desktop/copy_text_to_video/t2v_mvp/app/worker.py)
- **新增**:
    - `task_generate_keyframes`: 批量生成分镜的关键帧。
    - `task_generate_video_segments`: 基于审核过的关键帧生成视频片段。
    - `task_stitch_video`: 使用 `moviepy` 或 `ffmpeg` 将分段视频拼接为成片。

### D. 视频合成工具 (Utilities)
- **新增**: `app/utils/video_utils.py`，负责视频的拼接、转场处理和最终导出。
- **依赖**: 在 `requirements.txt` 中添加 `moviepy`。

### E. 前端交互 (Frontend)
- **文件**: [VideoGenerator.tsx](file:///Users/thomas/Desktop/copy_text_to_video/t2v_mvp/frontend/src/components/VideoGenerator.tsx)
- **变更**: 增加分镜预览组件、关键帧审核（勾选/重试）逻辑，支持展示多阶段生成进度。

## 4. 假设与决策 (Assumptions & Decisions)
- **模型选择**: 继续优先使用通义万相 (DashScope) API，因其在国内访问稳定且 T2I/I2V 链条完整。
- **审核机制**: 第一阶段实现简单的“全选/全通过”逻辑，后续迭代支持单镜头编辑。
- **合成库**: 选择 `moviepy` 进行合成，因其 Python 接口友好，易于集成到 Celery 任务中。

## 5. 验证步骤 (Verification)
1. **单元测试**: 测试 `Text -> Storyboard JSON` 的拆解准确性。
2. **集成测试**: 模拟一个包含 3 个镜头的分镜，验证从关键帧生成到视频合成的全链路。
3. **前端演示**: 在前端界面观察分镜拆解结果及关键帧展示。
