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

async def _get_refresh_token_by_raw(db: AsyncSession, raw_token: str) -> RefreshToken | None:
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))
    )
    return result.scalar_one_or_none()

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

async def refresh_tokens(db: AsyncSession, raw_refresh_token: str) -> TokenPair:
    row = await _get_refresh_token_by_raw(db, raw_refresh_token)

    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if row.revoked_at is not None:
        # Reuse of an already-rotated token signals theft/leak.
        # Small grace window absorbs harmless client-side retries/races.
        age = (utcnow() - row.revoked_at).total_seconds()
        if age > settings.REFRESH_REUSE_GRACE_SECONDS:
            await _revoke_family(db, row.family_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token reuse detected; session revoked",
            )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if row.expires_at < utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    user = await get_user_by_id(db, row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    # Claim the right to rotate this token before creating anything new,
    # so a lost race never leaves an orphaned token row behind.
    won = await _revoke_token_row(db, row)
    if not won:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Concurrent refresh, retry")

    new_pair = await issue_token_pair(db, user, row.family_id)
    new_row = await _get_refresh_token_by_raw(db, new_pair.refresh_token)
    row.replaced_by = new_row.id
    await db.commit()

    return new_pair


async def logout(db: AsyncSession, raw_refresh_token: str) -> None:
    row = await _get_refresh_token_by_raw(db, raw_refresh_token)
    if row is not None and row.revoked_at is None:
        await _revoke_token_row(db, row)