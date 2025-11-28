import sys
import os
# Add the current directory to the path so we can import app modules
sys.path.insert(0, os.path.abspath('.'))

from fastapi.testclient import TestClient
from app.main import app

# Create a test client
client = TestClient(app)

def test_health():
    """Test the health check endpoint"""
    response = client.get("/health")
    print(f"Response status code: {response.status_code}")
    print(f"Response JSON: {response.json()}")
    
    if response.status_code == 200:
        data = response.json()
        if data.get("status") == "healthy" and data.get("service") == "auth-service":
            print("Health check endpoint is working correctly!")
            return True
        else:
            print("Health check endpoint returned unexpected data")
            return False
    else:
        print("Health check endpoint is not accessible")
        return False

if __name__ == "__main__":
    test_health()