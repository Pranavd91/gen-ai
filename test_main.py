from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_createUser():
    response = client.get("/api/users")

    assert response.status_code == 201
    # assert response.json() == { "username": "satyasm",
    # "email": "satysam@gmail.com",
    # "id": 2}