import logging
import json
import os
import requests
import tempfile
import redis.asyncio as redis
from http import HTTPStatus
from celery import shared_task
from app.config import get_settings
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.task import GenerationTask
from app.schemas.storyboard import Storyboard, Shot, StylePack
from app.utils.video_utils import stitch_videos

logger = logging.getLogger("t2v_mvp")
settings = get_settings()

# 初始化 Redis 客户端 (使用本地 Mock 降级逻辑)
# 在无法连接到真实 Redis 时，自动切换到 fakeredis
def get_redis_client():
    try:
        # 尝试连接真实 Redis
        client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        return client
    except Exception as e:
        logger.warning(f"无法初始化 Redis 客户端: {e}")
        from fakeredis import FakeAsyncRedis
        return FakeAsyncRedis(decode_responses=True)

redis_client = get_redis_client()

async def safe_redis_get(key: str):
    global redis_client
    try:
        return await redis_client.get(key)
    except Exception as e:
        logger.warning(f"Redis GET 失败，切换到 Mock 模式: {e}")
        # 如果是连接错误，动态替换为 FakeRedis
        from fakeredis import FakeAsyncRedis
        if not isinstance(redis_client, FakeAsyncRedis):
            redis_client = FakeAsyncRedis(decode_responses=True)
        return await redis_client.get(key)

async def safe_redis_setex(key: str, seconds: int, value: str):
    global redis_client
    try:
        await redis_client.setex(key, seconds, value)
    except Exception as e:
        logger.warning(f"Redis SETEX 失败，切换到 Mock 模式: {e}")
        from fakeredis import FakeAsyncRedis
        if not isinstance(redis_client, FakeAsyncRedis):
            redis_client = FakeAsyncRedis(decode_responses=True)
        await redis_client.setex(key, seconds, value)

# 初始化 LangChain ChatOpenAI (兼容 DashScope)
llm = ChatOpenAI(
    api_key=settings.QWEN_API_KEY,
    model=settings.QWEN_LLM_MODEL,
    base_url=settings.QWEN_BASE_URL
)

STORYBOARD_GEN_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位获得过奥斯卡奖的资深电影导演和分镜艺术家。
你的任务是将用户的“文案/要点列表”转化为极其专业、画面丰富且具有电影感的结构化分镜 JSON。

### 核心创作原则：
1. **视觉多样性（反重复）**：禁止在相邻镜头中使用完全相同的画面描述或构图。每个镜头必须有独特的视觉重点。
2. **细节丰富度**：画面描述（scene/subject）不能只说“一只狗”，要描述它的品种、毛发纹理、眼神、动态微表情。场景要包含光影、环境材质、颗粒感等。
3. **叙事逻辑**：镜头之间要遵循电影语言逻辑（如：全景开场建立环境 -> 中景交代动作 -> 特写刻画情绪 -> 动感镜头收尾）。
4. **拒绝空话**：不要使用“精美的”、“高质量的”等抽象词，要用具体的视觉元素描述。

输出格式必须严格遵守以下 JSON 结构：
{{
  "project": {{
    "title": "项目标题",
    "duration_sec": 视频总时长,
    "aspect_ratio": "9:16",
    "style_pack": {{
      "style_prompt": "全片统一的电影风格、材质、光影基调（例如：电影级写实、胶片质感、赛博朋克霓虹光影）",
      "negative_prompt": "通用反向词",
      "color": "具体的调色描述（例如：青橙电影色调、低饱和冷色调）",
      "camera": "全片统一的镜头质感（例如：35mm anamorphic lens, shallow depth of field）",
      "motion": "整体运镜风格（例如：slow cinematic, steadycam flow）",
      "seed_lock": true
    }}
  }},
  "shots": [
    {{
      "id": "S1",
      "intent": "这一镜头的核心叙事目标",
      "duration_sec": 镜头时长,
      "scene": "用中文极其详细地描述环境：包含具体的材质、光效、天气、空间层次",
      "subject": "用中文极其详细地描述主体：包含主体的姿态、质感、微小的动态、服饰细节",
      "composition": "用中文描述构图要点：具体的摄影机角度、景别、构图法则（例如：低角度、斜角构图、三分法）",
      "shot_motion": "用中文描述具体的镜头运动：带速度感的描述（例如：快速推近到眼神、平稳的平移跟拍）",
      "key_elements": ["关键元素1", "关键元素2"],
      "voiceover": "用中文编写详细的旁白内容",
      "lines": "用中文编写人物台词"
    }}

约束条件：
1. 严禁镜头间的描述雷同。
2. 描述语字数要充足， scene 和 subject 的总和建议在 50-100 字之间。
3. 所有字段（包括 scene, subject, composition, shot_motion 等）必须使用中文输出，禁止出现英文专业术语。
4. 必须生成恰好 {shot_count} 个分镜镜头（shots 数组的长度必须为 {shot_count}）。
5. 仅输出 JSON 字符串，不要包含任何 Markdown 格式。"""),
    ("user", "这是详细的扩充剧本内容：\n\n{user_idea}")
])

async def generate_storyboard_json(user_idea: str) -> dict:
    """
    将文案拆分为结构化分镜 JSON
    """
    logger.info(f"Generating storyboard JSON for idea: {user_idea}")
    
    # 使用 json 模式（如果 LLM 支持）或直接解析输出
    chain = STORYBOARD_GEN_PROMPT | llm | StrOutputParser()
    
    try:
        response_text = await chain.ainvoke({
            "user_idea": user_idea,
            "shot_count": settings.STORYBOARD_SHOT_COUNT
        })
        # 清理可能存在的 Markdown 代码块标记
        cleaned_text = response_text.strip()
        if cleaned_text.startswith("```json"):
            cleaned_text = cleaned_text[7:-3].strip()
        elif cleaned_text.startswith("```"):
            cleaned_text = cleaned_text[3:-3].strip()
            
        storyboard_data = json.loads(cleaned_text)
        # 校验是否符合 Pydantic 模型
        Storyboard.model_validate(storyboard_data)
        return storyboard_data
    except Exception as e:
        logger.error(f"Error generating storyboard JSON: {e}")
        raise ValueError(f"无法生成有效的分镜 JSON: {e}")

# 定义脚本扩写提示词模板
STORY_EXPANSION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深的电影编剧和导演。
你的任务是将用户简单的视频想法扩写为一段极其详细、具有叙事性、充满画面感且逻辑连贯的电影剧本。

扩写要求：
1. **叙事逻辑**：剧本必须包含明确的开场、情节推进和高潮/总结。
2. **细节描写**：详细描述环境的变化、主体的动作细节、光影的流转。
3. **情绪渲染**：通过视觉和听觉（旁白）的描写，建立起剧本的情绪基调。
4. **长度要求**：字数在 300-600 字之间，确保有足够的内容供后续拆解为 {shot_count} 个左右的分镜。

输出要求：
- 直接输出扩写后的剧本正文，不要包含任何解释性文字或标题。
- 使用中文输出。"""),
    ("user", "{user_idea}")
])

async def expand_video_script(user_idea: str) -> str:
    """
    使用 LangChain 将用户的简单想法扩写为专业视频提示词
    """
    cache_key = f"t2v_mvp:expanded_script:{user_idea}"
    cached = await safe_redis_get(cache_key)
    if cached:
        logger.info(f"Cache hit for expanded script: {user_idea}")
        return cached

    logger.info(f"Expanding script for idea: {user_idea}")
    
    chain = STORY_EXPANSION_PROMPT | llm | StrOutputParser()
    
    try:
        # 使用 ainvoke 进行异步调用
        expanded_prompt = await chain.ainvoke({
            "user_idea": user_idea,
            "shot_count": settings.STORYBOARD_SHOT_COUNT
        })
        
        # 缓存 24 小时
        await safe_redis_setex(cache_key, 86400, expanded_prompt)
        print(expanded_prompt,'expanded_prompt')
        return expanded_prompt
    except Exception as e:
        logger.error(f"Error expanding script with LLM: {e}")
        # 降级处理：返回原提示词并附带简单修饰
        return f"高质量、电影级质感：{user_idea}，细节丰富，动态自然。"

from app.schemas.storyboard import Storyboard, Shot, StylePack

def build_shot_prompt(shot: Shot, style_pack: StylePack) -> str:
    """
    根据 Style Pack 和 Shot 字段拼接最终提示词
    """
    elements = ", ".join(shot.key_elements)
    shot_part = f"{shot.scene} | {shot.subject} | {shot.composition} | {elements}"
    return f"{style_pack.style_prompt} | {shot_part} | {style_pack.camera} | {style_pack.motion}"

async def submit_storyboard_task(user_idea: str) -> dict:
    """
    主入口：文案 -> 扩充剧本 -> 分镜 -> 关键帧全流程异步任务
    """
    # 1. 扩充剧本 (先将简单想法变为详细叙事)
    expanded_script = await expand_video_script(user_idea)
    
    # 2. 生成分镜 JSON (基于扩充后的剧本进行拆解)
    storyboard_data = await generate_storyboard_json(expanded_script)
    # 将扩充剧本也存入结果中，确保持久化显示
    storyboard_data["expanded_script"] = expanded_script
    
    # 3. 存入数据库作为主任务
    async with AsyncSessionLocal() as db:
        new_task = GenerationTask(
            task_type="storyboard",
            status="storyboard_generated",
            prompt=user_idea,
            result=json.dumps(storyboard_data)
        )
        db.add(new_task)
        await db.commit()
        await db.refresh(new_task)
        
        return {
            "id": new_task.id,
            "status": "storyboard_generated",
            "expanded_script": expanded_script,
            "storyboard": storyboard_data
        }

async def start_storyboard_keyframes(task_id: int) -> dict:
    """
    手动启动分镜的关键帧生成流程
    """
    async with AsyncSessionLocal() as db:
        stmt = select(GenerationTask).where(GenerationTask.id == task_id)
        result = await db.execute(stmt)
        db_task = result.scalar_one_or_none()
        
        if not db_task or db_task.status != "storyboard_generated":
            raise ValueError("任务状态不正确，无法启动关键帧生成")
            
        db_task.status = "processing"
        await db.commit()
        
        # 启动 Celery 任务
        process_storyboard_task.delay(task_id)
        
        return {"id": task_id, "status": "processing"}

from app.utils.video_utils import stitch_videos

@shared_task(name="app.services.ai_service.process_storyboard_task")
def process_storyboard_task(db_task_id: int):
    """
    分镜处理第一步：为每个分镜生成关键帧 (T2I)
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    
    settings = get_settings()
    sync_url = settings.DATABASE_URL.replace("+aiosqlite", "").replace("+asyncpg", "")
    engine = create_engine(sync_url)
    
    with Session(engine) as session:
        main_task = session.get(GenerationTask, db_task_id)
        if not main_task: return
        
        storyboard = Storyboard.model_validate_json(main_task.result)
        style_pack = storyboard.project.style_pack
        
        # 为每个分镜创建子任务进行 T2I
        for shot in storyboard.shots:
            shot_prompt = build_shot_prompt(shot, style_pack)
            sub_task = GenerationTask(
                parent_id=main_task.id,
                task_type="keyframe",
                status="pending",
                prompt=shot_prompt
            )
            session.add(sub_task)
            session.commit()
            session.refresh(sub_task)
            
            # 启动 T2I 任务
            generate_image_task.delay(sub_task.id)
            
        main_task.status = "awaiting_review"
        session.commit()

@shared_task(name="app.services.ai_service.check_video_segments_and_stitch", bind=True, max_retries=100, default_retry_delay=30)
def check_video_segments_and_stitch(self, main_task_id: int):
    """
    轮询所有分段视频状态，全部完成后进行拼接
    """
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    
    settings = get_settings()
    sync_url = settings.DATABASE_URL.replace("+aiosqlite", "").replace("+asyncpg", "")
    engine = create_engine(sync_url)
    
    with Session(engine) as session:
        main_task = session.get(GenerationTask, main_task_id)
        # 查找所有子任务
        stmt = select(GenerationTask).where(GenerationTask.parent_id == main_task_id, GenerationTask.task_type == "video_segment")
        sub_tasks = session.execute(stmt).scalars().all()
        
        if not all(t.status == "completed" for t in sub_tasks):
            if any(t.status == "failed" for t in sub_tasks):
                main_task.status = "failed"
                session.commit()
                return "Some segments failed"
            raise self.retry()
            
        # 全部完成，开始拼接
        video_urls = []
        for t in sub_tasks:
            res = json.loads(t.result)
            video_urls.append(res["video_url"])
            
        output_dir = os.path.join(os.getcwd(), "static", "videos")
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"final_{main_task_id}.mp4")
        
        try:
            stitch_videos(video_urls, output_path)
            main_task.status = "completed"
            main_task.result = json.dumps({"video_url": f"/static/videos/final_{main_task_id}.mp4"})
            session.commit()
        except Exception as e:
            main_task.status = "failed"
            main_task.result = json.dumps({"error": str(e)})
            session.commit()

@shared_task(
    name="app.services.ai_service.generate_image_task", 
    bind=True,
    max_retries=60,
    default_retry_delay=10
)
def generate_image_task(self, db_task_id: int, dashscope_task_id: str = None):
    """
    Celery 任务：提交并轮询可灵 Kling v3 T2I (关键帧) 任务。
    """
    import dashscope
    from dashscope import ImageSynthesis
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    
    settings = get_settings()
    dashscope.api_key = settings.WANX_API_KEY
    
    sync_url = settings.DATABASE_URL.replace("+aiosqlite", "").replace("+asyncpg", "")
    engine = create_engine(sync_url)
    
    with Session(engine) as session:
        db_task = session.get(GenerationTask, db_task_id)
        if not db_task: return
        
        if not dashscope_task_id:
            try:
                # 修复 "got multiple values for keyword argument 'input'" 报错
                # 统一使用 input 字典来传递 prompt，不再同时使用位置参数和 input 参数
                rsp = ImageSynthesis.async_call(
                    model="kling/kling-v3-image-generation",
                    input={
                        "prompt": db_task.prompt.strip()
                    },
                    parameters={
                        "n": 1,
                        "aspect_ratio": "9:16" if "9:16" in db_task.prompt else "16:9",
                        "resolution": "1k"
                    }
                )
                if rsp.status_code != HTTPStatus.OK:
                    db_task.status = "failed"
                    db_task.result = json.dumps({"error": rsp.message})
                    session.commit()
                    return
                
                dashscope_task_id = rsp.output.task_id
                db_task.status = "processing"
                db_task.result = json.dumps({"dashscope_task_id": dashscope_task_id})
                session.commit()
                raise self.retry(kwargs={"db_task_id": db_task_id, "dashscope_task_id": dashscope_task_id})
            except Exception as e:
                if "Retry" in type(e).__name__: raise
                db_task.status = "failed"
                db_task.result = json.dumps({"error": str(e)})
                session.commit()
                return

        # 轮询状态
        try:
            check_rsp = ImageSynthesis.fetch(task=dashscope_task_id)
            if check_rsp.status_code != HTTPStatus.OK: raise self.retry(kwargs={"db_task_id": db_task_id, "dashscope_task_id": dashscope_task_id})
            
            task_status = check_rsp.output.task_status
            if task_status == "SUCCEEDED":
                # 可灵 3.0 图像生成的返回结果通常在 results[0].url
                image_url = check_rsp.output.results[0].url
                db_task.status = "completed"
                db_task.result = json.dumps({"image_url": image_url})
                session.commit()
                return image_url
            elif task_status == "FAILED":
                db_task.status = "failed"
                db_task.result = json.dumps({"error": check_rsp.output.get("message", "Unknown error")})
                session.commit()
            else:
                raise self.retry(kwargs={"db_task_id": db_task_id, "dashscope_task_id": dashscope_task_id})
        except Exception as e:
            if "Retry" in type(e).__name__: raise
            raise self.retry(exc=e, kwargs={"db_task_id": db_task_id, "dashscope_task_id": dashscope_task_id})

@shared_task(
    name="app.services.ai_service.generate_video_task", 
    bind=True,
    max_retries=60, # 最多重试 60 次 (约 10 分钟)
    default_retry_delay=10 # 每次重试间隔 10 秒
)
def generate_video_task(self, db_task_id: int, dashscope_task_id: str = None, image_url: str = None):
    """
    Celery 任务：提交并轮询通义万相视频生成任务。
    支持 T2V (无 image_url) 和 I2V (有 image_url)。
    """
    import dashscope
    from dashscope import VideoSynthesis
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    
    settings = get_settings()
    dashscope.api_key = settings.WANX_API_KEY
    
    sync_url = settings.DATABASE_URL.replace("+aiosqlite", "").replace("+asyncpg", "")
    engine = create_engine(sync_url)
    
    with Session(engine) as session:
        db_task = session.get(GenerationTask, db_task_id)
        if not db_task:
            return f"Task {db_task_id} not found"

        # 情况 A: 尚未提交任务给 DashScope
        if not dashscope_task_id:
            try:
                logger.info(f"Submitting video task for DB ID {db_task_id}...")
                
                params = {
                    "model": settings.WANX_VIDEO_MODEL,
                    "prompt": db_task.prompt
                }
                # 如果提供了 image_url，则作为 I2V 任务提交
                if image_url:
                    params["img_url"] = image_url
                
                rsp = VideoSynthesis.async_call(**params)
                
                if rsp.status_code != HTTPStatus.OK:
                    db_task.status = "failed"
                    db_task.result = json.dumps({"error": rsp.message})
                    session.commit()
                    return f"Submission failed: {rsp.message}"
                
                dashscope_task_id = rsp.output.task_id
                db_task.status = "processing"
                db_task.celery_task_id = self.request.id
                db_task.result = json.dumps({"dashscope_task_id": dashscope_task_id, "image_url": image_url})
                session.commit()
                
                # 提交成功后，立即发起第一次重试进行轮询
                raise self.retry(kwargs={
                    "db_task_id": db_task_id,
                    "dashscope_task_id": dashscope_task_id,
                    "image_url": image_url
                })
                
            except Exception as e:
                if "Retry" in type(e).__name__:
                    raise
                logger.error(f"Exception in submission: {e}")
                db_task.status = "failed"
                db_task.result = json.dumps({"error": str(e)})
                session.commit()
                return

        # 情况 B: 已经有 dashscope_task_id，进行状态检查
        try:
            check_rsp = VideoSynthesis.fetch(task=dashscope_task_id)
            if check_rsp.status_code != HTTPStatus.OK:
                # API 错误，稍后重试
                raise self.retry(kwargs={
                    "db_task_id": db_task_id,
                    "dashscope_task_id": dashscope_task_id,
                    "image_url": image_url
                })
            
            task_status = check_rsp.output.task_status
            logger.info(f"Polling task {dashscope_task_id}: {task_status}")
            
            if task_status == "SUCCEEDED":
                video_url = check_rsp.output.video_url
                db_task.status = "completed"
                db_task.result = json.dumps({"video_url": video_url, "image_url": image_url})
                session.commit()
                return f"Success: {video_url}"
            elif task_status == "FAILED":
                db_task.status = "failed"
                db_task.result = json.dumps({"error": check_rsp.output.message, "image_url": image_url})
                session.commit()
                return f"Failed: {check_rsp.output.message}"
            else:
                # 仍在处理中，继续重试
                raise self.retry(kwargs={
                    "db_task_id": db_task_id,
                    "dashscope_task_id": dashscope_task_id,
                    "image_url": image_url
                })
                
        except Exception as e:
            if "Retry" in type(e).__name__:
                raise
            logger.error(f"Exception in polling: {e}")
            raise self.retry(exc=e, kwargs={
                "db_task_id": db_task_id,
                "dashscope_task_id": dashscope_task_id,
                "image_url": image_url
            })

async def approve_storyboard_and_generate_video(main_task_id: int) -> dict:
    """
    用户审核通过后，启动分段视频生成 (I2V)
    """
    async with AsyncSessionLocal() as db:
        main_task = await db.get(GenerationTask, main_task_id)
        if not main_task or main_task.status != "awaiting_review":
            raise ValueError("任务不存在或状态不正确")
            
        # 1. 查找所有已完成的关键帧子任务
        from sqlalchemy import select
        stmt = select(GenerationTask).where(GenerationTask.parent_id == main_task_id, GenerationTask.task_type == "keyframe")
        result = await db.execute(stmt)
        keyframe_tasks = result.scalars().all()
        
        # 2. 为每个关键帧启动 I2V 任务
        for k_task in keyframe_tasks:
            if k_task.status != "completed": continue
            
            k_res = json.loads(k_task.result)
            image_url = k_res["image_url"]
            
            # 创建 I2V 子任务
            sub_task = GenerationTask(
                parent_id=main_task_id,
                task_type="video_segment",
                status="pending",
                prompt=k_task.prompt
            )
            db.add(sub_task)
            await db.commit()
            await db.refresh(sub_task)
            
            # 启动 I2V 任务
            generate_video_task.delay(sub_task.id, image_url=image_url)
            
        # 3. 更新主任务状态并启动拼接检查任务
        main_task.status = "generating_video"
        await db.commit()
        
        check_video_segments_and_stitch.delay(main_task_id)
        
        return {"status": "processing", "main_task_id": main_task_id}

async def submit_video_gen_task(user_idea: str) -> dict:
    """
    提交异步视频生成任务：
    1. 预处理脚本（扩写）
    2. 存入数据库
    3. 启动 Celery 任务
    """
    # 1. 扩写脚本
    expanded_prompt = await expand_video_script(user_idea)
    
    # 2. 创建数据库记录
    async with AsyncSessionLocal() as db:
        new_task = GenerationTask(
            task_type="video_gen",
            status="pending",
            prompt=expanded_prompt
        )
        db.add(new_task)
        await db.commit()
        await db.refresh(new_task)
        
        # 3. 启动 Celery 任务
        # 这里使用 .delay() 将任务推送到队列（Demo 环境下会立即在当前线程执行）
        generate_video_task.delay(new_task.id)
        
        return {
            "id": new_task.id,
            "status": new_task.status,
            "expanded_prompt": expanded_prompt
        }

async def get_task_status_async(task_id: int) -> dict:
    """
    获取视频生成任务状态，如果是分镜任务，返回所有子任务
    """
    async with AsyncSessionLocal() as db:
        stmt = select(GenerationTask).where(GenerationTask.id == task_id)
        result = await db.execute(stmt)
        db_task = result.scalar_one_or_none()
        
        if not db_task:
            return None
        
        task_data = {
            "id": db_task.id,
            "task_type": db_task.task_type,
            "status": db_task.status,
            "prompt": db_task.prompt,
            "result": json.loads(db_task.result) if db_task.result else None,
            "created_at": db_task.created_at
        }
        
        # 如果是分镜任务，返回子任务
        if db_task.task_type == "storyboard":
            sub_stmt = select(GenerationTask).where(GenerationTask.parent_id == task_id)
            sub_res = await db.execute(sub_stmt)
            sub_tasks = sub_res.scalars().all()
            task_data["sub_tasks"] = [
                {
                    "id": t.id,
                    "task_type": t.task_type,
                    "status": t.status,
                    "result": json.loads(t.result) if t.result else None
                } for t in sub_tasks
            ]
            
        return task_data
