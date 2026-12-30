"""
FastAPI dependencies — database session, current user extraction.
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import async_session, get_session
from app.core.sentinel import decode_access_token
from app.models.user import User

security_scheme = HTTPBearer(auto_error=False)

LOCAL_USER_EMAIL = "local@theoker.local"


async def get_db() -> AsyncSession:
    """Yield an async database session."""
    async for session in get_session():
        yield session


async def get_local_user(db: AsyncSession) -> User:
    """The user everything belongs to while auth is disabled: the oldest account, else a new one."""
    oldest = select(User).order_by(User.created_at).limit(1)
    user = (await db.execute(oldest)).scalar_one_or_none()
    if user is None:
        # Own session so it is committed at once. "!" matches no password.
        async with async_session() as session:
            session.add(User(name="Local User", email=LOCAL_USER_EMAIL, password_hash="!"))
            try:
                await session.commit()
            except IntegrityError:  # a parallel request created it first
                pass
        user = (await db.execute(oldest)).scalar_one()
    return user


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Extract and validate the current user from the JWT token."""
    if not settings.AUTH_ENABLED:
        return await get_local_user(db)
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authenticated")
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user


def require_local() -> None:
    """Routes that read this computer are only for the single local user (auth off)."""
    if settings.AUTH_ENABLED:
        raise HTTPException(status_code=403, detail="Only available in local single-user mode")
