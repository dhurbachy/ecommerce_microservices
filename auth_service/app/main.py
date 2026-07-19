from fastapi import FastAPI
import uvicorn
from config import settings

app=FastAPI(title="Auth Services")

if __name__=="__main__":
    uvicorn.run("main:app",host=settings.BACKEND_HOST,port=settings.BACKEND_PORT,reload=True)