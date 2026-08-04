from fastapi import FastAPI,Request,status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker
import uvicorn
import os
from config import settings
from database import engine,Base
from contextlib import asynccontextmanager
from routers import auth_routes,admin_routes
from seed import seed_database
from sqlalchemy.ext.asyncio import AsyncSession
@asynccontextmanager
async def lifespan(app:FastAPI):
    async with engine.begin() as conn:
         await conn.run_sync(Base.metadata.create_all)
         
    async_session_factory = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session_factory() as session:
        try:
            await seed_database(session)
        except Exception as e:
            print(f"❌ Database seeding failed: {e}")
    yield
    engine.dispose()


app=FastAPI(title="Auth Services",lifespan=lifespan,docs_url="/auth-service/docs",openapi_url="/auth-service/openapi.json")
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
CORSMiddleware,
allow_origins=['*'],
allow_credentials=["*",],
allow_headers=["*"],
allow_methods=["*"]
)
app.include_router(auth_routes.router,prefix="/api/v1")
app.include_router(admin_routes.router,prefix="/api/v1")


@app.exception_handler(Exception)
async def catchall_error_boundary(request: Request, exc: Exception):
   
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal operational error occurred"},
    )

@app.get("/health")
def health():
    """
    Server Operational Verfication
    """
    return {"status":"operational"}

# if __name__=="__main__":
    # uvicorn.run("main:app",host=settings.BACKEND_HOST,port=int(settings.BACKEND_PORT),reload=True)