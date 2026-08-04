import asyncio
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from database import Base
from models import User, Role, Permission 

PWD_CONTEXT = CryptContext(schemes=["bcrypt"], deprecated="auto")

DEFAULT_PERMISSIONS = [
    {"name": "order:create", "description": "Can create orders"},
    {"name": "order:read", "description": "Can view orders"},
    {"name": "system:manage", "description": "Root configuration control"},
    {"name": "iam:manage", "description": "Root IAM management control"},
]

DEFAULT_ROLES = [
    {
        "name": "admin",
        "description": "Full privileges",
        "permissions": ["order:create", "order:read", "system:manage", "iam:manage"]
    },
    {
        "name": "user",
        "description": "Standard user access",
        "permissions": ["order:read"]
    }
]

async def seed_database(session: AsyncSession):
    print("🚀 Seeding Auth Service structural DB...")

    # 1. Seed Permissions
    permission_map = {}
    for perm_data in DEFAULT_PERMISSIONS:
        query = await session.execute(select(Permission).where(Permission.name == perm_data["name"]))
        existing_perm = query.scalar_one_or_none()
        
        if not existing_perm:
            perm = Permission(name=perm_data["name"], description=perm_data["description"])
            session.add(perm)
            await session.flush()  
            permission_map[perm_data["name"]] = perm
        else:
            permission_map[perm_data["name"]] = existing_perm

    # 2. Seed Roles
    admin_role_obj = None
    for role_data in DEFAULT_ROLES:
        query = await session.execute(select(Role).where(Role.name == role_data["name"]))
        existing_role = query.scalar_one_or_none()

        if not existing_role:
            role = Role(name=role_data["name"], description=role_data["description"])
            for perm_name in role_data["permissions"]:
                perm_obj = permission_map.get(perm_name)
                if perm_obj:
                    role.permissions.append(perm_obj)
            
            session.add(role)
            await session.flush()
            if role_data["name"] == "admin":
                admin_role_obj = role
        else:
            if role_data["name"] == "admin":
                admin_role_obj = existing_role

    # 3. Seed Admin User
    admin_email = "admin@example.com"
    query = await session.execute(select(User).where(User.email == admin_email))
    existing_admin = query.scalar_one_or_none()

    if not existing_admin and admin_role_obj:
        hashed_password = PWD_CONTEXT.hash("AdminPassword123!")
        admin_user = User(
            email=admin_email,
            hashed_password=hashed_password,
            is_active=True
        )
        admin_user.roles.append(admin_role_obj)
        session.add(admin_user)
        print(f"👤 Admin context user generated.")
    
    await session.commit()
    print("🎉 Database seeded.")
