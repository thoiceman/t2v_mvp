from celery import Celery
from app.config import get_settings

settings = get_settings()

# 初始化 Celery 实例
# 在 Demo 环境下，如果没有真实 Redis，我们使用 SQLite 作为 Broker 和 Backend
celery_app = Celery(
    "t2v_mvp_tasks",
    broker=settings.REDIS_URL if not settings.DEBUG else "sqla+sqlite:///celery_broker.sqlite",
    backend=settings.REDIS_URL if not settings.DEBUG else "db+sqlite:///celery_backend.sqlite",
    include=['app.services.ai_service']
)

# 配置 Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_always_eager=False,
    task_eager_propagates=False
)
