import jwt
from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from datetime import datetime
from enum import Enum
import settings
from starlette.status import HTTP_401_UNAUTHORIZED, HTTP_403_FORBIDDEN
from models import AsyncSessionFactory
from models.user import User

# pyjwt: pip install pyjwt

from threading import Lock

class SingletonMeta(type):
    """
    This is a thread-safe implementation of Singleton.
    """
    _instances = {}
    _lock: Lock = Lock()

    def __call__(cls, *args, **kwargs):
        with cls._lock:
            if cls not in cls._instances:
                instance = super().__call__(*args, **kwargs)
                cls._instances[cls] = instance
        return cls._instances[cls]

class TokenTypeEnum(Enum):
    ACCESS_TOKEN = 1
    REFRESH_TOKEN = 2

class AuthHandler(metaclass=SingletonMeta):
    security = HTTPBearer()
    # Authorization: Bearer {token}
    secret = settings.JWT_SECRET_KEY

    def _encode_token(self, user_id: int, type: TokenTypeEnum):
        payload = dict(
            iss=user_id,
            sub=str(type.value)
        )
        if type == TokenTypeEnum.ACCESS_TOKEN:
            exp = datetime.now() + settings.JWT_ACCESS_TOKEN_EXPIRES
        else:
            exp = datetime.now() + settings.JWT_REFRESH_TOKEN_EXPIRES
        return jwt.encode(payload, self.secret, algorithm='HS256')


    def encode_login_token(self, user_id: int):
        access_token = self._encode_token(user_id, TokenTypeEnum.ACCESS_TOKEN)
        refresh_token = self._encode_token(user_id, TokenTypeEnum.REFRESH_TOKEN)
        login_token = dict(
            access_token=f"{access_token}",
            refresh_token=f"{refresh_token}"
        )
        return login_token

    def encode_update_token(self, user_id):
        access_token = self._encode_token(user_id, TokenTypeEnum.ACCESS_TOKEN)
        update_token = dict(
            access_token=f"{access_token}"
        )
        return update_token

    def decode_access_token(self, token):
        # ACCESS TOKEN: 不可用（过期，或有问题），都用403错误
        try:
            payload = jwt.decode(token, self.secret, algorithms=['HS256'])
            if str(payload['sub']) != str(TokenTypeEnum.ACCESS_TOKEN.value):
                raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail='Token类型错误！')
            return payload['iss']
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail='Access Token已过期')
        except jwt.InvalidSignatureError:
            # 专门捕获签名错误：这说明 Secret Key 100% 不对
            raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail='Token签名不匹配，请检查Secret Key')
        except jwt.DecodeError:
            # 专门捕获解码错误：Token 格式根本不对
            raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail='Token格式非法或损坏')
        except Exception as e:
            # 捕获所有其他错误并返回具体信息
            raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail=f'未知错误: {str(e)}')

    def decode_refresh_token(self, token):
        # REFRESH TOKEN: 不可用（过期，或有问题），都用401错误
        try:
            payload = jwt.decode(token, self.secret, algorithms=['HS256'])
            if payload['sub'] != int(TokenTypeEnum.REFRESH_TOKEN.value):
                raise HTTPException(status_code=HTTP_401_UNAUTHORIZED, detail='Token类型错误')
            return payload['iss']
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=HTTP_401_UNAUTHORIZED, detail='Refresh Token已过期')
        except jwt.InvalidTokenError as e:
            print(f"JWT Decode Error: {str(e)}")  # 在控制台查看具体的错误
            raise HTTPException(status_code=HTTP_401_UNAUTHORIZED, detail='Refresh Token不可用')

    async def auth_access_dependency(self, auth: HTTPAuthorizationCredentials = Security(security)):
        user = await self._get_active_user_from_credentials(auth)
        return user.id

    def auth_refresh_dependency(self, auth: HTTPAuthorizationCredentials = Security(security)):
        return self.decode_refresh_token(auth.credentials)

    async def _get_active_user_from_credentials(self, auth: HTTPAuthorizationCredentials) -> User:
        user_id = self.decode_access_token(auth.credentials)
        async with AsyncSessionFactory() as session:
            user = await session.get(User, user_id)
            if not user:
                raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail='用户不存在或已被删除')
            if not user.is_active:
                raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail='该用户已被禁用')
            return user

    async def auth_active_user_dependency(self, auth: HTTPAuthorizationCredentials = Security(security)) -> User:
        return await self._get_active_user_from_credentials(auth)

    async def auth_admin_dependency(self, auth: HTTPAuthorizationCredentials = Security(security)) -> User:
        user = await self._get_active_user_from_credentials(auth)
        if not user.is_admin:
            raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail='仅管理员可访问')
        return user
