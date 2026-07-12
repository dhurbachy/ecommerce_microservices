from fastapi import FastAPI
import uvicorn
app=FastAPI(title="Order Service")

@app.get("/status")
def health_status():
    return {"status":"operational"}

if __name__== "__main__":
    uvicorn.run("main:app",host="0.0.0.0",port=8001,reload=True)