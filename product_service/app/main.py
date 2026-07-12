from fastapi import FastAPI
import uvicorn

app=FastAPI(title="Product Services")

@app.get("/")
def status_check():
    return {"status":"operational"}

if __name__=="__main__":
 uvicorn.run("main:app",host="0.0.0.0",port=8002,reload=True)

