from celery import Celery
from app.config import get_settings

settings = get_settings()

# 初始化 Celery 实例
# 在 Demo 环境下，如果没有真实 Redis，我们使用 SQLite 作为 Broker 和 Backend
celery_app = Celery(
    "t2v_mvp_tasks",
    broker=settings.REDIS_URL if not settings.DEBUG else "sqla+sqlite:///celery_broker.sqlite",
    backend=settings.REDIS_URL if not settings.DEBUG else "db+sqlite:///celery_backend.sqlite"
)

# 配置 Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    # 注意：由于我们在 generate_video_task 中使用了 self.retry 非阻塞重试机制
    # 如果开启 task_always_eager=True，抛出的 Retry 异常会直接穿透到 FastAPI 导致 500 错误
    # 因此这里必须设置为 False，让任务真正放入内存 Broker 中异步执行
    task_always_eager=False,
    task_eager_propagates=False
)

# 自动发现任务
celery_app.autodiscover_tasks(["app.services.ai_service"])
