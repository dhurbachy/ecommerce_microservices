import os
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from database import engine, SessionLocal
from models import Base
from routers import product_routes
from config import settings
from kafka_client import init_kafka_consumer,close_kafka_consumer
@asynccontextmanager
async def lifespan(app:FastAPI):
    await init_kafka_consumer()
    async with engine.begin() as conn:
         await conn.run_sync(Base.metadata.create_all)
    yield
    engine.dispose()
    await close_kafka_consumer()


app=FastAPI(title="Product Services",lifespan=lifespan,docs_url="/product-service/docs", openapi_url="/product-service/openapi.json")
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(product_routes.router,prefix="/api/v1")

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