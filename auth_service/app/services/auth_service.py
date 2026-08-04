from datetime import timedelta

from fastapi import HTTPException,status
from sqlalchemy import select,update
from sqlalchemy.ext.asyncio import AsyncSession
from config import settings
from models import RefreshToken,User,new_uuid,utcnow,Role,Permission
from schemas import PermissionCreate, RoleCreate, TokenPair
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
    role_result = await db.execute(select(Role).where(Role.name == "user"))
    default_role = role_result.scalars().first()
    if default_role:
        user.roles.append(default_role)
        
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
    access_token = create_access_token(user.id, user.role_list,user.permission_list)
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


async def create_dynamic_permission(db: AsyncSession, payload: PermissionCreate) -> Permission:
    result = await db.execute(select(Permission).where(Permission.name == payload.name))
    if result.scalars().first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Permission identifier already exists")
    
    perm = Permission(name=payload.name, description=payload.description)
    db.add(perm)
    await db.commit()
    await db.refresh(perm)
    return perm

async def get_all_permissions(db: AsyncSession) -> list[Permission]:
    """Retrieve all explicit dynamic action permissions."""
    result = await db.execute(select(Permission).order_by(Permission.name))
    return list(result.scalars().all())

async def get_permission_by_id(db: AsyncSession, permission_id: str) -> Permission:
    """Retrieve a permission string layout by its database ID."""
    permission = await db.get(Permission, permission_id)
    if not permission:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permission not found")
    return permission

async def update_permission(db: AsyncSession, permission_id: str, payload: PermissionCreate) -> Permission:
    """Update a permission action context string securely."""
    permission = await get_permission_by_id(db, permission_id)
    
    if permission.name != payload.name:
        existing = await db.execute(select(Permission).where(Permission.name == payload.name))
        if existing.scalars().first():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Permission name already in use")
            
    permission.name = payload.name
    permission.description = payload.description
    await db.commit()
    await db.refresh(permission)
    return permission

async def delete_permission(db: AsyncSession, permission_id: str) -> None:
    """Remove a system permission string and detach it from all active roles."""
    permission = await get_permission_by_id(db, permission_id)
    await db.delete(permission)
    await db.commit()


async def create_dynamic_role(db: AsyncSession, payload: RoleCreate) -> Role:
    result = await db.execute(select(Role).where(Role.name == payload.name))
    if result.scalars().first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Role name already registered")
        
    role = Role(name=payload.name, description=payload.description)
    db.add(role)
    await db.commit()
    await db.refresh(role)
    return role

async def get_all_roles(db: AsyncSession) -> list[Role]:
    """Retrieve all roles registered in the system."""
    result = await db.execute(select(Role).order_by(Role.name))
    return list(result.scalars().all())

async def get_role_by_id(db: AsyncSession, role_id: str) -> Role:
    """Retrieve a single role container by its ID."""
    role = await db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    return role

async def update_role(db: AsyncSession, role_id: str, payload: RoleCreate) -> Role:
    """Update role metadata parameters safely."""
    role = await get_role_by_id(db, role_id)
    
    # Check name collisions if the name is changing
    if role.name != payload.name:
        existing = await db.execute(select(Role).where(Role.name == payload.name))
        if existing.scalars().first():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Role name already in use")
            
    role.name = payload.name
    role.description = payload.description
    await db.commit()
    await db.refresh(role)
    return role

async def delete_role(db: AsyncSession, role_id: str) -> None:
    """Delete a role container. Cascades cleanly through association links."""
    role = await get_role_by_id(db, role_id)
    await db.delete(role)
    await db.commit()


async def link_permissions_to_role(db: AsyncSession, role_id: str, permission_ids: list[str]) -> Role:
    role = await db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target Role not found")
        
    perm_result = await db.execute(select(Permission).where(Permission.id.in_(permission_ids)))
    valid_permissions = perm_result.scalars().all()
    
    # Overwrites/replaces with current authorized batch array mapping cleanly
    role.permissions = list(valid_permissions)
    await db.commit()
    await db.refresh(role)
    return role

async def assign_roles_to_user(db: AsyncSession, user_id: str, role_ids: list[str]) -> User:
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target User not found")
        
    role_result = await db.execute(select(Role).where(Role.id.in_(role_ids)))
    valid_roles = role_result.scalars().all()
    
    user.roles = list(valid_roles)
    await db.commit()
    await db.refresh(user)
    return user