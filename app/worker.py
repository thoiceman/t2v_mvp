from app.celery_app import celery_app
# 显式导入任务模块以注册任务
import app.services.ai_service

# 这个文件现在主要作为 Celery 启动的入口点
# 启动命令: celery -A app.worker:celery_app worker --loglevel=info
