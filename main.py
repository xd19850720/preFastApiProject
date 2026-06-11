from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI
from fastapi_mail import FastMail, ConnectionConfig
from pydantic import SecretStr, EmailStr
import settings
from fastapi_mail import FastMail,MessageSchema,MessageType
from fastapi import Depends
from dependencies import  get_mail
from aiosmtplib import SMTPResponseException
from routers.auth_router import router as auth_router
from routers.name_router import router as name_router
from routers.admin_router import router as admin_router

from routers.rag_router import router as rag_router

app = FastAPI()
app.include_router(auth_router)
app.include_router(name_router)
app.include_router(admin_router)

app.include_router(rag_router)

# 1. 引入跨域中间件
from fastapi.middleware.cors import CORSMiddleware

# 2. 添加跨域配置 (必须放在注册路由 router 之前)
app.add_middleware(
    CORSMiddleware,
    # allow_origins 允许跨域的域名列表。
    # 用 ["*"] 代表允许所有前端地址访问，这在本地开发调试时最方便。
    allow_origins=["*"],

    # 如果你想严格一点，只允许你用 Live Server 开的端口，可以写成：
    # allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],

    allow_credentials=True,
    allow_methods=["*"],  # 允许所有的请求方式 (GET, POST, OPTIONS 等)
    allow_headers=["*"],  # 允许所有的请求头
)

@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.get("/hello/{name}")
async def say_hello(name: str):
    return {"message": f"Hello {name}"}


# @app.get("/mail/test")
# async def say_hello(
#         email:str,
#         mail:FastMail = Depends(get_mail),
# ):
#     message = MessageSchema(
#         subject="hello",
#         recipients=[email],
#         body=f"hello {email}",
#         subtype=MessageType.plain,  # 纯文本类型的邮件
#     )
#     try:
#         await mail.send_message(message)
#     except SMTPResponseException as e:
#         if e.code==-1 and b"\\x00\\x00\\x00" in str(e).encode():  # fastapi未处理非标准响应，我们忽略
#             print("忽略QQ邮箱SMTP关闭阶段的非标准响应，邮件已发送成功")
#     return {"message": "邮件发送成功！"}
