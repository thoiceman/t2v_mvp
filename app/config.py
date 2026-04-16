from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

from typing import List

class Settings(BaseSettings):
    # App
    APP_NAME: str = "T2V MVP"
    DEBUG: bool = True # 默认为 True 以便本地直接使用 SQLite 运行
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "production"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173", "http://localhost:8000"]


    # Security
    SECRET_KEY: str = "default_secret_key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./test.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # AI Models
    QWEN_API_KEY: str = ""
    QWEN_LLM_MODEL: str = "qwen-max"
    QWEN_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    WANX_API_KEY: str = ""
    WANX_VIDEO_MODEL: str = "wan2.2-t2v-turbo"
    STORYBOARD_SHOT_COUNT: int = 1  # 默认生成 6 个分镜

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

@lru_cache()
def get_settings() -> Settings:
    return Settings()
