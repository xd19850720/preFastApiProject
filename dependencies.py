from core.mail import create_mail_instance
from fastapi_mail import FastMail
from models import AsyncSessionFactory
from sqlalchemy.ext.asyncio.session import AsyncSession


async def get_mail() -> FastMail:
    return create_mail_instance()


async def get_session() -> AsyncSession:
	session = AsyncSessionFactory()
	try:
		yield session
	finally:
		await session.close()

