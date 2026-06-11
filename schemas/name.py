from pydantic import BaseModel, Field, model_validator
from typing import Annotated, Literal, List
from .agent import NameSchema

CategoryLiteral = Literal["人名", "企业名", "宠物名"]

class NameIn(BaseModel):
    category: Annotated[CategoryLiteral, Field("人名", description="命名场景：人名/企业名/宠物名")]
    surname: Annotated[str, Field("", description="姓氏（企业名和宠物名可为空）")]
    gender: Annotated[Literal["不限", "男", "女"], Field("不限", description="性别（人名专属）")]
    length: Annotated[Literal["不限", "单字", "两字", "多字"], Field("不限", description="字数要求")]
    other: Annotated[str | None, Field("", description="核心诉求、行业属性或性格特征")]
    exclude: Annotated[List[str], Field([], description="排除的名字")]

    @model_validator(mode="after")
    def validate_fields_by_category(self) -> "NameIn":
        # 如果是人名，必须填写姓氏
        if self.category == "人名" and not self.surname:
            raise ValueError("生成人名时，姓氏不能为空！")
        return self

class NameOut(BaseModel):
    names: List[NameSchema]

# 新增：用于第二轮及以后反馈的请求模型
class FeedbackIn(BaseModel):
    thread_id: str = Field(..., description="前端必须回传的会话ID (UUID)")
    category: Literal["人名", "企业名", "宠物名"] = Field(..., description="路由依据")
    feedback: str = Field(..., description="用户的修改意见，例如：换成五行属水的字")

# 新增：为了让前端能接着聊，必须把 thread_id 一起返回
class NameWithThreadOut(BaseModel):
    thread_id: str
    names: List[NameSchema]