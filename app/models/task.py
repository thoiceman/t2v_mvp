from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.database import Base

class GenerationTask(Base):
    __tablename__ = "generation_tasks"

    id = Column(Integer, primary_key=True, index=True)
    parent_id = Column(Integer, index=True, nullable=True) # 用于关联子任务 (如分镜下的关键帧生成)
    task_type = Column(String, index=True) # "storyboard", "keyframe", "video_segment", "video_gen"
    status = Column(String, default="pending") # "pending", "processing", "completed", "failed"
    prompt = Column(String)
    result = Column(String, nullable=True)
    celery_task_id = Column(String, nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
