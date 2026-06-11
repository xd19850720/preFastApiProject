from fastapi import APIRouter, Depends, HTTPException
from schemas.name import NameIn, NameWithThreadOut, FeedbackIn
from core.workflow import generate_names_v2, feedback_names
from core.auth import AuthHandler
import traceback

auth_handler = AuthHandler()
# 注意：如果你之前改成了 path=""，这里前缀保持 /name 即可
router = APIRouter(prefix="/name")


@router.post(path="/generate", response_model=NameWithThreadOut)
async def take_names_first_time(
        data: NameIn,
        user_id: int = Depends(auth_handler.auth_access_dependency)
):
    """【第一轮】首次提交起名需求"""
    try:
        result = await generate_names_v2(data, user_id)
        return NameWithThreadOut(
            thread_id=result["thread_id"],
            names=result["data"].get("names", [])
        )
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="首次生成失败，请检查服务端日志")

@router.post(path="/feedback", response_model=NameWithThreadOut)
async def take_names_feedback(
        data: FeedbackIn,
        user_id: int = Depends(auth_handler.auth_access_dependency)
):
    """【第二轮及以后】带着 thread_id 提供修改意见"""
    try:
        result = await feedback_names(data, user_id)
        return NameWithThreadOut(
            thread_id=result["thread_id"],
            names=result["data"].get("names", [])
        )
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="微调失败，请确认 thread_id 是否正确")

# @router.post(path="/", response_model=NameOut)
# async def take_names(
#         data: NameIn,
#         user_id: int = Depends(auth_handler.auth_access_dependency)
# ):
#     try:
#         # 调用全新的 LangGraph 工作流
#         # output_data = await generate_names_v2(data)
#         output_data = await generate_names_v2(data, user_id)
#         return NameOut(names=output_data.get("names", []))
#     except Exception as e:
#         # 在服务端控制台打印完整的错误堆栈
#         traceback.print_exc()
#         # 将错误信息包装成 JSON 抛给前端（也就是你的测试工具）
#         raise HTTPException(status_code=500, detail=f"智能体执行失败: {str(e)}")