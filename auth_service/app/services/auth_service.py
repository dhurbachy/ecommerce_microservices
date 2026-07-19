from datetime import timedelta

from fastapi import HTTPException,status
from sqlalchemy import select,update
from sqlalchemy.ext.asyncio import AsyncSession
from config import settings
from models import RefreshToken,User,new_uuid,utcnow
from schemas import TokenPair
from security import (create_access_token,generate_refresh_token,hash_password,hash_token,verify_password)

async def get_user_by_email(db:AsyncSession,email:str)->User|None:
    result=await db.execute(select(User).where(User.email==email))
    return result.scalar_one_or_none()

async def get_user_by_id(db:AsyncSession,user_id:str)->User|None:
    return await db.get(User,user_id)

async def create_user(db:AsyncSession,email:str,password:str)->User:
    existing=await get_user_by_email(db,email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="Email Already Registered")
    user=User(email=email,hashed_password=hash_password(password))
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

async def authenticate_user(db:AsyncSession,email:str,password:str)->User:
    user=await get_user_by_email(db,email)
    if user is None or not verify_password(password,user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Invalid Credential")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="Account Disabled")
    return user


# ---- Refresh token storage ----

async def _store_refresh_token(db: AsyncSession, user_id: str, raw_token: str, family_id: str) -> RefreshToken:
    row = RefreshToken(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        family_id=family_id,
        expires_at=utcnow() + timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row

async def _revoke_token_row(db: AsyncSession, row: RefreshToken, replaced_by: str | None = None) -> bool:
    """Atomically revoke a row only if not already revoked.
    Returns False if a concurrent request already won the race."""
    result = await db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == row.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow(), replaced_by=replaced_by)
    )
    await db.commit()
    return result.rowcount == 1

async def _revoke_family(db: AsyncSession, family_id: str) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    await db.commit()

async def issue_token_pair(db: AsyncSession, user: User, family_id: str) -> TokenPair:
    raw_refresh = generate_refresh_token()
    await _store_refresh_token(db, user.id, raw_refresh, family_id)
    access_token = create_access_token(user.id, user.role_list)
    return TokenPair(access_token=access_token, refresh_token=raw_refresh)

async def login(db: AsyncSession, email: str, password: str) -> TokenPair:
    user = await authenticate_user(db, email, password)
    family_id = new_uuid()  # new lineage for this login session
    return await issue_token_pair(db, user, family_id)