from pydantic import BaseModel, Field
from typing import Annotated, List

class NameSchema(BaseModel):
    name: Annotated[str, Field(..., description="姓名")]
    reference: Annotated[str, Field(..., description="出处")]
    moral: Annotated[str, Field(..., description="寓意")]
    # 👇 新增：强迫大模型为每个名字设计一个专属域名
    domain: str = Field(..., description="为该品牌设计的纯小写 .com 域名，例如: astar.com")
    # 👇 新增：默认状态，稍后由我们的工具自动填入
    domain_status: str = Field(default="正在查询...", description="域名的注册状态")

class NameResultSchema(BaseModel):
    names: List[NameSchema]


