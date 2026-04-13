from pydantic import BaseModel, Field

class StoryRequest(BaseModel):
    prompt: str = Field(..., min_length=2, max_length=1000, description="用户输入的提示词灵感")
