from fastapi import Request, status
from fastapi.responses import JSONResponse
from app.logging import logger

async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global Exception on {request.url.path}: {str(exc)}", exc_info=True)
    # 安全修复：生产环境中不暴露具体异常细节给客户端
    detail = str(exc) if request.app.debug else "服务器内部发生错误，请稍后重试"
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"success": False, "message": "Internal Server Error", "detail": detail},
    )
