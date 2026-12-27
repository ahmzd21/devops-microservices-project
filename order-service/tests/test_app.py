from app import app

def test_health_endpoint():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json()["service"] == "order-service"

def test_invalid_order_is_rejected():
    response = app.test_client().post("/api/orders", json={"product_id": -1, "quantity": 0})
    assert response.status_code == 400
