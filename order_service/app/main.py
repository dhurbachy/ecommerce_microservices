import os
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from google.genai.types import HttpOptions, HttpRetryOptions
from database import engine, SessionLocal
from models import Base
from config import settings

@asynccontextmanager
async def lifespan(app:FastAPI):
   Base.metadata.create_all(bind=engine)

   yield

   engine.dispose()

app=FastAPI(title="Order Services",lifespan=lifespan)

origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# app.include_router(auth_router.router,prefix="/api")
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


if __name__=="__main__":
    uvicorn.run("main:app",host=settings.BACKEND_HOST,port=settings.BACKEND_PORT,reload=True)