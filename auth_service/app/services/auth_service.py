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
