from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_createUser():
    
    payload = {
            "username": "satvvyasm",
            "email": "satyvvsam@gmail.com"
            }

    response = client.post("/api/users", json=payload)

    assert response.status_code == 201
    assert response.json()["username"] == payload["username"]
    assert response.json()["email"] == payload["email"]
    assert "id" in response.json()