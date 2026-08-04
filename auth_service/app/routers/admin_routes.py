from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

import services.auth_service as authService
from database import get_db
from dependencies import PermissionChecker 
from schemas import (
    PermissionCreate,
    PermissionOut,
    RoleCreate,
    RoleOut,
    AssignPermissionsToRole,
    AssignRolesToUser,
    UserOut,
)

router = APIRouter(prefix="/admin/iam", tags=["Identity & Access Management"])

# Lock down all management routes to users holding this explicit runtime permission
iam_guard = Depends(PermissionChecker("iam:manage"))


# --- Permission Management ---

@router.post("/permissions", response_model=PermissionOut, status_code=status.HTTP_201_CREATED, dependencies=[iam_guard])
async def create_permission(body: PermissionCreate, db: AsyncSession = Depends(get_db)):
    """Dynamically register a new permission string in the system."""
    return await authService.create_dynamic_permission(db, body)

@router.get("/permissions", response_model=list[PermissionOut], dependencies=[iam_guard])
async def list_permissions(db: AsyncSession = Depends(get_db)):
    """Retrieve all explicit dynamic action permissions."""
    return await authService.get_all_permissions(db)

@router.get("/permissions/{permission_id}", response_model=PermissionOut, dependencies=[iam_guard])
async def get_permission(permission_id: str, db: AsyncSession = Depends(get_db)):
    """Retrieve a single permission by its database ID."""
    return await authService.get_permission_by_id(db, permission_id)


@router.put("/permissions/{permission_id}", response_model=PermissionOut, dependencies=[iam_guard])
async def update_permission(permission_id: str, body: PermissionCreate, db: AsyncSession = Depends(get_db)):
    """Update a specific permission action context string securely."""
    return await authService.update_permission(db, permission_id, body)

@router.delete("/permissions/{permission_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[iam_guard])
async def delete_permission(permission_id: str, db: AsyncSession = Depends(get_db)):
    """Remove a system permission string and detach it from all active roles."""
    await authService.delete_permission(db, permission_id)
# --- Role Management ---

@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED, dependencies=[iam_guard])
async def create_role(body: RoleCreate, db: AsyncSession = Depends(get_db)):
    """Dynamically create a new role container."""
    return await authService.create_dynamic_role(db, body)

@router.get("/roles", response_model=list[RoleOut], dependencies=[iam_guard])
async def list_roles(db: AsyncSession = Depends(get_db)):
    """Retrieve all roles registered in the system along with their assigned permissions."""
    return await authService.get_all_roles(db)

@router.get("/roles/{role_id}", response_model=RoleOut, dependencies=[iam_guard])
async def get_role(role_id: str, db: AsyncSession = Depends(get_db)):
    """Retrieve a single role layout by its database ID."""
    return await authService.get_role_by_id(db, role_id)

@router.put("/roles/{role_id}", response_model=RoleOut, dependencies=[iam_guard])
async def update_role(role_id: str, body: RoleCreate, db: AsyncSession = Depends(get_db)):
    """Update role metadata parameters safely."""
    return await authService.update_role(db, role_id, body)

@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[iam_guard])
async def delete_role(role_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a role container. Cascades cleanly through user mappings."""
    await authService.delete_role(db, role_id)
    
@router.post("/roles/{role_id}/permissions", response_model=RoleOut, dependencies=[iam_guard])
async def assign_permissions_to_role(
    role_id: str, body: AssignPermissionsToRole, db: AsyncSession = Depends(get_db)
):
    """Link an array of permission IDs to a specific role."""
    return await authService.link_permissions_to_role(db, role_id, body.permission_ids)


# --- User Security Assignment ---

@router.post("/users/{user_id}/roles", response_model=UserOut, dependencies=[iam_guard])
async def assign_roles_to_user(
    user_id: str, body: AssignRolesToUser, db: AsyncSession = Depends(get_db)
):
    """Attach an array of role IDs directly to a target user profile."""
    return await authService.assign_roles_to_user(db, user_id, body.role_ids)
