from fastapi import APIRouter, Query, Depends, HTTPException
from pydantic import EmailStr
from typing import Annotated
from dependencies import get_mail, get_session
from fastapi_mail import FastMail, MessageSchema, MessageType
from sqlalchemy.ext.asyncio.session import AsyncSession
import string
import random
from repository.user_repo import EmailCodeRepository
from schemas import ResponseOut
import logging
from aiosmtplib import SMTPResponseException, SMTPException

# 配置日志，方便查看具体错误
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

@router.get("/getData")
async def getData():
   return ResponseOut()

@router.post("/postData")
async def postData():
   return ResponseOut()


from redis.asyncio import Redis
from core.redis import get_redis

# EmailStr  pydantic 的邮箱格式校验类型，自动验证输入的字符串是不是合法邮箱
# Query(...) 这个参数是必填的，标记这个参数是 URL 查询参数
@router.get("/code",response_model=ResponseOut)
async def get_email_code(email:Annotated[EmailStr,Query(...)],
                         mail:FastMail=Depends(get_mail),
                         session:AsyncSession=Depends(get_session),
                         redis: Redis = Depends(get_redis)):
    # 1.生成4位数验证码
    source = string.digits*4
    code = ''.join(random.sample(source,4))

    # 2.创建消息对象
    message = MessageSchema(
        subject="【ai起名字app】注册验证码",
        recipients=[email],
        body=f"您的验证码为：{code}，五分钟有效！",
        # subtype = 邮件正文是什么格式
        # MessageType.plain = 纯文本格式
        subtype=MessageType.plain
    )

    try:


        logger.info(f"开始向 {email} 发送验证码：{code}")
        await mail.send_message(message)
        logger.info(f"邮件发送成功：{email}")

        #
        email_code_repo = EmailCodeRepository(session=session)
        await email_code_repo.create(str(email), code)
        await redis.set(f"register:code:{email}", code, ex=300)

        return {"result": "success", "message": "验证码已发送至您的邮箱"}

    except (SMTPResponseException, SMTPException) as e:
        # 捕获SMTP具体错误并记录
        logger.error(f"SMTP邮件发送失败：{e.code} - {e.message}")

        error_str = str(e)
        if "-1" in error_str and r"\x00" in error_str:
            logger.warning("QQ邮箱SMTP非标准响应，但邮件已发送")
            print("⚠️ 忽略 QQ 邮箱 SMTP 关闭阶段的非标准响应（邮件已成功发送）")
            # 将邮箱和验证码存储到数据库中
            email_code_repo = EmailCodeRepository(session=session)
            await email_code_repo.create(str(email), code)
            await redis.set(f"register:code:{email}", code, ex=300)

            return ResponseOut()
        else:
            # 捕获所有其他错误
            logger.error(f"未知错误：{str(e)}", exc_info=True)
            raise HTTPException(status_code=500, detail="邮件发送失败！")

from schemas.user_schemas import UserCreateSchema,RegisterIn
from repository.user_repo import UserRepository
@router.post("/register", response_model=ResponseOut)
async def register(
    data: RegisterIn,
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
):
    user_repo = UserRepository(session=session)
    # 1. 判断邮箱是否存在
    email_exist = await user_repo.email_is_exist(email=str(data.email))
    if email_exist:
        raise HTTPException(400, detail="该邮箱已经存在！")
    # 2. 校验收证码是否正确
    # email_code_repo = EmailCodeRepository(session=session)
    # email_code_match = email_code_repo.check_email_code(email=str(data.email), code=str(
    #     data.code))

    redis_key = f"register:code:{data.email}"
    saved_code = await redis.get(redis_key)
    if not saved_code:
        # 如果 Redis 里没有，说明要么压根没发，要么过了 5 分钟已经自动过期删除了
        raise HTTPException(400, detail="验证码已过期或未发送！")

    if saved_code != str(data.code):
        raise HTTPException(400, detail="验证码错误！")
    # if not email_code_match:
    #     raise HTTPException(400, detail='邮箱或验证码错误！')
    try:
        await user_repo.create(UserCreateSchema(email=str(data.email),
            password=data.password, username=data.username))

        # 4. 安全防御：注册成功后，立刻删掉 Redis 里的验证码！
        # 防止有人拿着这个还没过期的验证码，去疯狂发恶意请求（防重放攻击）
        await redis.delete(redis_key)
    except Exception as e:
        raise HTTPException(500, detail=str(e))
    return ResponseOut()

from core.auth import AuthHandler
from schemas.user_schemas import LoginIn
from models.user import User
from schemas.user_schemas import LoginOut

auth_handler = AuthHandler()

@router.post(path='/login', response_model=LoginOut)
async def login(
    data: LoginIn,
    session: AsyncSession = Depends(get_session),
):
    # 1. 创建user_repo对象
    user_repo = UserRepository(session=session)
    # 2. 根据邮箱查找用户
    user: User | None = await user_repo.get_by_email(str(data.email))
    if not user:
        raise HTTPException(status_code=400, detail="该用户不存在！")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="该用户已被禁用！")
    if not user.check_password(data.password):
        raise HTTPException(status_code=400, detail="邮箱或密码错误！")
    # 3. 生成JWT Token
    tokens = auth_handler.encode_login_token(user.id)
    return {
        "user": user,
        "token": tokens['access_token']
    }
