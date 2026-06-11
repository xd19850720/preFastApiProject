from sqlalchemy.ext.asyncio.session import AsyncSession
from models.user import User, EmailCode
from sqlalchemy import select, update, delete, exists, func, or_
from datetime import datetime, timedelta

class EmailCodeRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, email: str, code: str) -> EmailCode:
        async with self.session.begin():
            email_code = EmailCode(email=email, code=code)
            self.session.add(email_code)
        return email_code

    async def check_email_code(self, email: str, code: str) -> bool:
        async with self.session.begin():
            email_code: EmailCode|None = await self.session.scalar(select(EmailCode).filter(
                EmailCode.email == email,
                EmailCode.code == code
            ))
            if not email_code:
                return False
            if (datetime.now() - email_code.create_time) > timedelta(minutes=10):
                return False
            return True

from schemas.user_schemas import  UserCreateSchema
class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, user_id: int) -> User|None:
        async with self.session.begin():
            return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User|None:
        async with self.session.begin():
            return await self.session.scalar(select(User).filter(User.email==email))

    async def email_is_exist(self, email: str) -> bool:
        async with self.session.begin():
            stmt = select(exists().where(User.email==email))
            return await self.session.scalar(stmt)

    async def create(self, user_schema: UserCreateSchema) -> User:
        async with self.session.begin():
            user = User(**user_schema.model_dump())
            self.session.add(user)
            return user

    async def list_users(
            self,
            page: int,
            page_size: int,
            keyword: str | None = None,
            is_admin: bool | None = None,
            is_active: bool | None = None,
    ) -> tuple[int, list[User]]:
        filters = []
        if keyword:
            like_keyword = f"%{keyword}%"
            filters.append(or_(User.email.like(like_keyword), User.username.like(like_keyword)))
        if is_admin is not None:
            filters.append(User.is_admin == is_admin)
        if is_active is not None:
            filters.append(User.is_active == is_active)

        async with self.session.begin():
            total_stmt = select(func.count()).select_from(User)
            users_stmt = select(User).order_by(User.id.desc())
            if filters:
                total_stmt = total_stmt.where(*filters)
                users_stmt = users_stmt.where(*filters)
            total = await self.session.scalar(total_stmt)
            users = await self.session.scalars(
                users_stmt.offset((page - 1) * page_size).limit(page_size)
            )
            return total or 0, list(users)

    async def update_admin_fields(self, user_id: int, values: dict) -> User|None:
        async with self.session.begin():
            user = await self.session.get(User, user_id)
            if not user:
                return None
            for key, value in values.items():
                setattr(user, key, value)
            return user
