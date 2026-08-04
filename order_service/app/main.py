import os
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, Request, status,Depends                    
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from database import engine, SessionLocal
from models import Base
from routers import order_routes
from config import settings
from aiokafka import AIOKafkaProducer
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from opa_middleware import OPAAuthorizationMiddleware
from kafka_client import init_kafka_producer,close_kafka_producer,get_kafka_producer
kafka_resources={}
bearer_scheme = HTTPBearer()


@asynccontextmanager
async def lifespan(app:FastAPI):
    await init_kafka_producer()
    async with engine.begin() as conn:
         await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()
    await close_kafka_producer()

app=FastAPI(title="Order Services",lifespan=lifespan, docs_url="/order-service/docs",openapi_url="/order-service/openapi.json")

origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(OPAAuthorizationMiddleware,opa_url=settings.OPA_URL,exclude_paths=["/order-service/docs","/order-service/openapi.json","/order-service/health"])

app.include_router(order_routes.router,prefix="/api/v1")
# app.include_router(candidate.router,prefix="/api")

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
#     uvicorn.run("main:app",host=settings.BACKEND_HOST,port=settings.BACKEND_PORT,reload=True)