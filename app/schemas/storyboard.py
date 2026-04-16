from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Literal, Union

class StylePack(BaseModel):
    style_prompt: str = Field(..., description="固定风格描述")
    negative_prompt: str = Field(default="lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry", description="固定反向词")
    color: Optional[str] = Field(None, description="色调 (warm | cool | teal_orange 等)")
    camera: Optional[str] = Field(None, description="镜头质感 (如 35mm, shallow depth of field)")
    motion: Optional[str] = Field("slow cinematic push-in", description="运动强度")
    seed_lock: bool = Field(True, description="是否锁定 seed 以保持一致性")

class KeyframeCandidate(BaseModel):
    image_url: Optional[str] = None
    seed: Optional[int] = None
    score: Optional[float] = None

class KeyframeInfo(BaseModel):
    status: Literal["draft", "approved"] = "draft"
    candidates: List[KeyframeCandidate] = []
    approved_image_url: Optional[str] = None

class VideoSegment(BaseModel):
    status: Literal["pending", "done", "failed"] = "pending"
    video_url: Optional[str] = None
    provider: str = "DashScope"
    params: dict = Field(default_factory=lambda: {"fps": 24, "strength": 0.6})

class Shot(BaseModel):
    id: str
    intent: str = Field(..., description="要表达的卖点/情绪")
    duration_sec: int = Field(default=8, description="时长")
    scene: str = Field(..., description="场景描述")
    subject: str = Field(..., description="主体描述")
    composition: str = Field(..., description="构图要点")
    shot_motion: str = Field(default="push-in", description="镜头运动")
    key_elements: List[str] = []
    voiceover: Optional[Union[str, List[str]]] = Field(None, description="旁白内容")
    lines: Optional[Union[str, List[str]]] = Field(None, description="台词内容")
    keyframe: KeyframeInfo = Field(default_factory=KeyframeInfo)
    video_segment: VideoSegment = Field(default_factory=VideoSegment)

    @field_validator('voiceover', 'lines', mode='before')
    @classmethod
    def convert_list_to_str(cls, v):
        if isinstance(v, list):
            return " ".join(v) if v else None
        return v

class ProjectInfo(BaseModel):
    title: str
    duration_sec: int = 60
    aspect_ratio: str = "9:16"
    style_pack: StylePack
    provider_policy: dict = Field(default_factory=lambda: {
        "keyframe": ["DashScope"],
        "i2v": ["DashScope"]
    })

class Storyboard(BaseModel):
    project: ProjectInfo
    shots: List[Shot]
