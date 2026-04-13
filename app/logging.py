import logging
import sys
from app.config import get_settings

settings = get_settings()

def setup_logging():
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO
    
    # 统一日志格式
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    logging.basicConfig(
        level=log_level,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )

    # 抑制部分第三方库过多的 DEBUG 日志
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("asyncio").setLevel(logging.WARNING)

logger = logging.getLogger("t2v_mvp")
