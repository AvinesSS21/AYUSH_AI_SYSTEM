"""
Run script for AYUSH AI System - Fixed version
"""
import uvicorn
import os
import socket
from pathlib import Path

def get_local_ip():
    """Get local IP address"""
    try:
        # Create a socket connection to get local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

if __name__ == "__main__":
    # Create necessary directories
    Path("static/audio").mkdir(parents=True, exist_ok=True)
    Path("data").mkdir(exist_ok=True)
    Path("logs").mkdir(exist_ok=True)
    
    local_ip = get_local_ip()
    
    print("="*60)
    print("   AYUSH AI System - Starting...")
    print("="*60)
    print("\n📊 Features loaded:")
    print("   ✅ Multilingual Voice EHR (12+ languages)")
    print("   ✅ Disease Outbreak Detection")
    print("   ✅ Personalized Treatment Recommendations")
    print("   ✅ Real-time Dashboard")
    print("\n🌐 Access the application at:")
    print(f"   📍 Local: http://localhost:8000")
    print(f"   📍 Local IP: http://{local_ip}:8000")
    print(f"   📍 127.0.0.1: http://127.0.0.1:8000")
    print("\n📝 API Documentation: http://localhost:8000/docs")
    print("\n⚠️  If you can't connect, check:")
    print("   - Windows Firewall settings")
    print("   - Try using http://127.0.0.1:8000 instead")
    print("   - Make sure no other program is using port 8000")
    print("\nPress Ctrl+C to stop the server")
    print("="*60)
    
    # Use 127.0.0.1 instead of 0.0.0.0 for better compatibility
    uvicorn.run(
        "app:app",
        host="127.0.0.1",  # Changed from 0.0.0.0 to 127.0.0.1
        port=8000,
        reload=True,
        log_level="info"
    )