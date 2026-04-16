from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.logging import setup_logging
from app.exceptions import global_exception_handler
from app.routers import health, ai_generation
from app.celery_app import celery_app # 确保 Celery App 在 FastAPI 进程中初始化

settings = get_settings()

def create_app() -> FastAPI:
    # 1. 初始化日志
    setup_logging()

    # 2. 初始化 FastAPI 应用
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.VERSION,
        debug=settings.DEBUG,
        description="T2V MVP - Text to Video Storyboard Generation Engine API"
    )

    # 3. 挂载全局异常处理
    app.add_exception_handler(Exception, global_exception_handler)

    # 4. 配置 CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 5. 注册路由
    app.include_router(health.router, tags=["Health Check"])
    app.include_router(ai_generation.router, prefix="/api/v1/ai", tags=["AI Generation"])

    return app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, workers=settings.WORKERS, reload=settings.DEBUG)
