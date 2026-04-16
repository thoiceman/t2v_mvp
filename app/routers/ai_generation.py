from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from app.services import ai_service

router = APIRouter()

class StoryRequest(BaseModel):
    prompt: str

@router.post("/storyboard", response_model=dict)
async def generate_storyboard(req: StoryRequest):
    """提交异步分镜全流程任务 (T2I -> I2V)"""
    res = await ai_service.submit_storyboard_task(req.prompt)
    print(res,'res1111')
    return {"success": True, "data": res}

@router.post("/storyboard/{task_id}/start_keyframes", response_model=dict)
async def start_storyboard_keyframes(task_id: int):
    """手动启动分镜关键帧生成"""
    try:
        res = await ai_service.start_storyboard_keyframes(task_id)
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/storyboard/{task_id}/approve", response_model=dict)
async def approve_storyboard(task_id: int):
    """审核分镜关键帧并启动视频生成"""
    try:
        res = await ai_service.approve_storyboard_and_generate_video(task_id)
        return {"success": True, "data": res}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/tasks/{task_id}", response_model=dict)
async def get_task_status(task_id: int):
    """查询异步任务状态"""
    res = await ai_service.get_task_status_async(task_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    return {"success": True, "data": res}
