import os
os.environ.setdefault("USE_TORCH", "0")
os.environ.setdefault("TRANSFORMERS_NO_TORCH", "1")

from typing import TypedDict, List, Dict, Any, Literal
from langgraph.graph import StateGraph, END
from langchain_deepseek import ChatDeepSeek
from pydantic import SecretStr
from schemas.name import NameIn, FeedbackIn
from schemas.agent import NameResultSchema
from core.tools import check_com_domain
import asyncio
# 引入异步连接池和 PostgreSQL 记忆组件
from psycopg_pool import AsyncConnectionPool
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

# 1. 配置全局 PostgreSQL 异步连接池 (生产环境标准写法)
# 请确保账号、密码、端口与本地安装的 PostgreSQL 一致
DB_URI = "postgresql://postgres:123456@127.0.0.1:5432/ainame"
connection_pool = AsyncConnectionPool(DB_URI, max_size=10, open=False)

# 1. 定义图的状态（State）传递结构
class WorkflowState(TypedDict):
    user_id: int
    category: str
    surname: str
    gender: str
    length: str
    other: str
    exclude: List[str]
    final_output: Dict[str, Any]  # 存放下游 Agent 生成的结构化数据


# 2. 初始化 DeepSeek 大模型（共享底层实例）
llm = ChatDeepSeek(
    model="deepseek-chat",
    api_key=SecretStr("sk-34b3b2cddc314892a587c5485b8a0f5c"),
    temperature=1
)

# 让大模型直接绑定 Pydantic 结构化输出
structured_llm = llm.with_structured_output(NameResultSchema)


# ==================== 节点函数定义 ====================

async def supervisor_node(state: WorkflowState) -> Dict[str, Any]:
    """主管节点：记录请求日志，统一进行前置参数清洗或修正"""
    # 此处可扩展：若前端传入的 category 模糊，可通过 LLM 进行二次意图识别
    return {}


async def human_naming_node(state: WorkflowState) -> Dict[str, Any]:
    """人名专家专家节点"""
    prompt = f"""你是一位精通汉语言文学与传统文化的命名专家。请为用户创作富有文化底蕴的人名。
    【姓氏】: {state['surname']}
    【性别倾向】: {state['gender']}
    【字数限制】: {state['length']}
    【其它具体要求】: {state['other']}
    【避讳排除字】: {'、'.join(state['exclude'])}

    原则：平仄协调，优先从《诗经》《楚辞》或唐诗宋词中汲取灵感。确保名字有出处、有底蕴。请给出 5 个候选方案。
    """
    response = await structured_llm.ainvoke(prompt)
    return {"final_output": response.model_dump()}

from core.rag_service import retrieve_user_knowledge
async def company_naming_node(state: WorkflowState) -> Dict[str, Any]:
    """企业品牌节点（融合 RAG 增强检索）"""
    # 1. 获取当前用户身份
    current_user_id = state['user_id']

    # 2. 构造检索词，去 Chroma 里面查该用户上传的专属资料
    search_query = f"{state['other']} 品牌命名规范 行业词汇"
    rag_context = retrieve_user_knowledge(query=search_query, user_id=current_user_id)

    feedback_instruction = ""
    if state.get("feedback") and state.get("history_names"):
        feedback_instruction = f"""
            🟣 警告：这是一次微调请求！
            【上一轮你生成的名字是】：{state['history_names']}
            【用户的最新修改意见】：{state['feedback']}

            请严格保留上一轮中用户满意的部分，仅针对【修改意见】对这 5 个名字进行迭代优化！绝不能完全抛弃历史记录重新随机生成！
            """

    prompt = f"""你是一位精通商业品牌传播的资深顾问。请创作符合商业规范的公司名。

        【用户需求】
        行业或核心诉求: {state['other']}
        字数限制: {state['length']}
        避讳排除字: {'、'.join(state['exclude'])}

        【用户的专属私有知识库参考】
        {rag_context}

        🔴 核心纪律（最高优先级）：
        1. 必须遵守知识库和修改意见。
        2. 你必须为每个公司名构思一个绝佳的 .com 英文或拼音域名，填入 domain 字段（例如：hema.com 或 greenearth.com）。

        请在遵守以上纪律的前提下，给出 5 个候选方案。"""

    response = await structured_llm.ainvoke(prompt)

    if not response or not hasattr(response, 'names'):
        return {
            "final_output": {
                "names": [{"name": "生成失败", "reference": "无", "moral": "异常", "domain": "", "domain_status": ""}]},
            "history_names": ""
        }

    # ================= 🌟 挂载工具：并发执行域名校验 =================
    # 为了不让 5 个域名的查询排队，我们使用 asyncio.gather 进行并发查询（极速体验）
    tasks = [check_com_domain(n.domain) for n in response.names]
    statuses = await asyncio.gather(*tasks)

    # 将查询结果赋给大模型生成的对象
    for n, status in zip(response.names, statuses):
        n.domain_status = status
    # =================================================================

    names_str = ", ".join([n.name for n in response.names])

    return {
        "final_output": response.model_dump(),
        "history_names": names_str
    }


async def pet_naming_node(state: WorkflowState) -> Dict[str, Any]:
    """宠物起名节点"""
    prompt = f"""你是一位充满创意的宠物达人。请为用户的宠物起一些富有灵性、可爱或个性的名字。
    【宠物特征/性格/种类】: {state['other']}
    【字数限制】: {state['length']}
    【避讳排除字】: {'、'.join(state['exclude'])}

    原则：亲切好记、富有画面感或软萌感、方便日常呼唤（重叠词或元音结尾更佳）。请给出 5 个候选方案。
    """
    response = await structured_llm.ainvoke(prompt)
    return {"final_output": response.model_dump()}


# ==================== 路由逻辑定义 ====================

def route_by_category(state: WorkflowState) -> Literal["human", "company", "pet"]:
    """条件路由函数：根据状态中的类别决定分发到哪个节点"""
    category_map = {
        "人名": "human",
        "企业名": "company",
        "宠物名": "pet"
    }
    return category_map.get(state.get("category", "人名"), "human")


# ==================== 构建 LangGraph 工作流图 ====================

workflow = StateGraph(WorkflowState)

# 添加节点
workflow.add_node("supervisor", supervisor_node)
workflow.add_node("human", human_naming_node)
workflow.add_node("company", company_naming_node)
workflow.add_node("pet", pet_naming_node)

# 设置入口
workflow.set_entry_point("supervisor")

# 从主管节点出发，配置条件路由边
workflow.add_conditional_edges(
    "supervisor",
    route_by_category,
    {
        "human": "human",
        "company": "company",
        "pet": "pet"
    }
)

# 所有的下游叶子节点执行完毕后直接指向结束点
workflow.add_edge("human", END)
workflow.add_edge("company", END)
workflow.add_edge("pet", END)

# 编译工作流
# naming_graph = workflow.compile()

import uuid

memory: AsyncPostgresSaver | None = None
naming_graph = None
_memory_pool_lock = asyncio.Lock()
_memory_saver_lock = asyncio.Lock()
_naming_graph_lock = asyncio.Lock()
_memory_pool_opened = False


async def ensure_memory_pool_open():
    global _memory_pool_opened
    if _memory_pool_opened:
        return
    async with _memory_pool_lock:
        if not _memory_pool_opened:
            await connection_pool.open()
            _memory_pool_opened = True


async def get_memory_saver() -> AsyncPostgresSaver:
    global memory
    if memory is not None:
        return memory
    async with _memory_saver_lock:
        if memory is None:
            await ensure_memory_pool_open()
            memory = AsyncPostgresSaver(connection_pool)
        return memory


async def get_naming_graph():
    global naming_graph
    if naming_graph is not None:
        return naming_graph
    async with _naming_graph_lock:
        if naming_graph is None:
            saver = await get_memory_saver()
            naming_graph = workflow.compile(checkpointer=saver)
        return naming_graph


# 2. 初始化表结构（自动在 ainame 库中创建 checkpoints 等 4 张表）
async def init_db():
    saver = await get_memory_saver()
    await saver.setup()

# 确保在启动时执行建表
# asyncio.run(init_db())
async def generate_names_v2(name_info: NameIn,user_id: int) -> Dict[str, Any]:
    """提供给 Router 调用的统一异步接口"""
    graph = await get_naming_graph()
    thread_id = str(uuid.uuid4())
    initial_state = {
        "user_id": user_id,
        "category": name_info.category,
        "surname": name_info.surname,
        "gender": name_info.gender,
        "length": name_info.length,
        "other": name_info.other,
        "exclude": name_info.exclude,
        "feedback": "",
        "history_names": "",
        "final_output": {}
    }
    # 通过 config 传入 thread_id，LangGraph 会自动把 initial_state 存入数据库
    config = {"configurable": {"thread_id": thread_id}}
    final_state = await graph.ainvoke(initial_state, config=config)

    # 异步执行图
    # final_state = await naming_graph.ainvoke(initial_state)
    # return final_state["final_output"]
    return {"thread_id": thread_id, "data": final_state["final_output"]}


async def feedback_names(feedback_info: FeedbackIn, user_id: int) -> Dict[str, Any]:
    """【反馈微调】根据 UUID 唤醒数据库里的记忆"""
    graph = await get_naming_graph()
    # 只需要注入新的 feedback，LangGraph 会自动从 PG 库里把上一次的其他需求拼回来
    update_state = {
        "feedback": feedback_info.feedback,
        "category": feedback_info.category
    }

    config = {"configurable": {"thread_id": feedback_info.thread_id}}
    final_state = await graph.ainvoke(update_state, config=config)

    return {"thread_id": feedback_info.thread_id, "data": final_state["final_output"]}
