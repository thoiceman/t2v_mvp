import logging
import json
import redis.asyncio as redis
from http import HTTPStatus
from app.config import get_settings
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.task import GenerationTask
from app.worker import celery_app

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

# 定义脚本扩写提示词模板
STORY_EXPANSION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深的电影导演和视频提示词专家。
你的任务是将用户简单的视频想法扩写为一段极其详细、具有画面感、适合AI视频生成模型（如Sora, Gen-3, 通义万相）的专业提示词。

请在扩写中包含以下要素：
1. **画面主体**：详细描述人物/物体的外貌、材质、服装。
2. **场景环境**：环境的地理位置、天气、背景细节。
3. **光影氛围**：光线的来源（如逆光、侧光）、色调（如冷色调、电影级暖调）。
4. **镜头语言**：运镜方式（如平移、推拉、手持感）、焦距（如微距、全景）。
5. **动态动作**：主体和环境的动态细节，物理模拟的真实度。

输出要求：
- 直接输出扩写后的提示词，不要包含任何解释性文字。
- 使用中文输出。
- 字数在 200-500 字之间。"""),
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
        expanded_prompt = await chain.ainvoke({"user_idea": user_idea})
        
        # 缓存 24 小时
        await safe_redis_setex(cache_key, 86400, expanded_prompt)
        return expanded_prompt
    except Exception as e:
        logger.error(f"Error expanding script with LLM: {e}")
        # 降级处理：返回原提示词并附带简单修饰
        return f"高质量、电影级质感：{user_idea}，细节丰富，动态自然。"

@celery_app.task(
    name="app.services.ai_service.generate_video_task", 
    bind=True,
    max_retries=60, # 最多重试 60 次 (约 10 分钟)
    default_retry_delay=10 # 每次重试间隔 10 秒
)
def generate_video_task(self, db_task_id: int, dashscope_task_id: str = None):
    """
    Celery 任务：提交并轮询通义万相视频生成任务。
    采用非阻塞式重调度 (Retry) 机制，释放 Worker 资源。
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
                
                # 对于标准的 T2V 模型 (如 wan2.7-t2v, wan2.2-t2v-turbo 等)
                rsp = VideoSynthesis.async_call(
                    model=settings.WANX_VIDEO_MODEL,
                    prompt=db_task.prompt
                )
                
                if rsp.status_code != HTTPStatus.OK:
                    db_task.status = "failed"
                    db_task.result = json.dumps({"error": rsp.message})
                    session.commit()
                    return f"Submission failed: {rsp.message}"
                
                dashscope_task_id = rsp.output.task_id
                db_task.status = "processing"
                db_task.celery_task_id = self.request.id
                db_task.result = json.dumps({"dashscope_task_id": dashscope_task_id})
                session.commit()
                
                # 提交成功后，立即发起第一次重试进行轮询
                raise self.retry(args=[db_task_id, dashscope_task_id])
                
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
                raise self.retry()
            
            task_status = check_rsp.output.task_status
            logger.info(f"Polling task {dashscope_task_id}: {task_status}")
            
            if task_status == "SUCCEEDED":
                video_url = check_rsp.output.video_url
                db_task.status = "completed"
                db_task.result = json.dumps({"video_url": video_url})
                session.commit()
                return f"Success: {video_url}"
            elif task_status == "FAILED":
                db_task.status = "failed"
                db_task.result = json.dumps({"error": check_rsp.output.message})
                session.commit()
                return f"Failed: {check_rsp.output.message}"
            else:
                # 仍在处理中，继续重试
                raise self.retry()
                
        except Exception as e:
            if "Retry" in type(e).__name__:
                raise
            logger.error(f"Exception in polling: {e}")
            raise self.retry(exc=e)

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
    获取视频生成任务状态
    """
    async with AsyncSessionLocal() as db:
        stmt = select(GenerationTask).where(GenerationTask.id == task_id)
        result = await db.execute(stmt)
        db_task = result.scalar_one_or_none()
        
        if not db_task:
            return None
        
        return {
            "id": db_task.id,
            "task_type": db_task.task_type,
            "status": db_task.status,
            "prompt": db_task.prompt,
            "result": json.loads(db_task.result) if db_task.result else None,
            "created_at": db_task.created_at
        }
