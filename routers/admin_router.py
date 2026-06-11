from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio.session import AsyncSession

from core.auth import AuthHandler
from dependencies import get_session
from models.user import User
from repository.user_repo import UserRepository
from schemas.user_schemas import AdminUserListOut, AdminUserSchema, AdminUserUpdateIn


router = APIRouter(prefix="/admin", tags=["admin"])
auth_handler = AuthHandler()


@router.get("/users", response_model=AdminUserListOut)
async def list_users(
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=100),
        keyword: str | None = Query(None),
        is_admin: bool | None = Query(None),
        is_active: bool | None = Query(None),
        admin_user: User = Depends(auth_handler.auth_admin_dependency),
        session: AsyncSession = Depends(get_session),
):
    user_repo = UserRepository(session=session)
    total, users = await user_repo.list_users(
        page=page,
        page_size=page_size,
        keyword=keyword,
        is_admin=is_admin,
        is_active=is_active,
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": users,
    }


@router.get("/users/{user_id}", response_model=AdminUserSchema)
async def get_user_detail(
        user_id: int,
        admin_user: User = Depends(auth_handler.auth_admin_dependency),
        session: AsyncSession = Depends(get_session),
):
    user_repo = UserRepository(session=session)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user


@router.patch("/users/{user_id}", response_model=AdminUserSchema)
async def update_user(
        user_id: int,
        data: AdminUserUpdateIn,
        admin_user: User = Depends(auth_handler.auth_admin_dependency),
        session: AsyncSession = Depends(get_session),
):
    values = data.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="没有可更新字段")

    if admin_user.id == user_id:
        if values.get("is_active") is False:
            raise HTTPException(status_code=400, detail="不能禁用当前管理员账号")
        if values.get("is_admin") is False:
            raise HTTPException(status_code=400, detail="不能取消当前管理员权限")

    user_repo = UserRepository(session=session)
    user = await user_repo.update_admin_fields(user_id, values)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user
