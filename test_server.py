"""
Test script to verify server is working
"""
from fastapi import FastAPI
import uvicorn

# Create a minimal test app
test_app = FastAPI(title="Test Server")

@test_app.get("/")
async def root():
    return {"message": "Server is working!", "status": "OK"}

@test_app.get("/test")
async def test():
    return {"status": "success", "data": "Test endpoint working"}

if __name__ == "__main__":
    print("="*50)
    print("Starting test server...")
    print("Try accessing:")
    print("  http://localhost:8000")
    print("  http://127.0.0.1:8000")
    print("="*50)
    
    uvicorn.run(
        test_app,
        host="127.0.0.1",
        port=8000,
        log_level="info"
    )