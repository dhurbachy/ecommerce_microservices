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

