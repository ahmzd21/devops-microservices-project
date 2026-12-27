import os
import requests
from flask import Flask, jsonify, request
import mysql.connector
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)
REQUESTS = Counter("http_requests_total", "HTTP requests", ["service", "method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request duration", ["service", "endpoint"])

def db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "shopuser"),
        password=os.getenv("DB_PASSWORD", "shop-pass-change-me"),
        database=os.getenv("DB_NAME", "shop"),
        connection_timeout=3,
    )

@app.before_request
def start_timer():
    request._started_at = __import__("time").time()

@app.after_request
def record_request(response):
    import time
    REQUESTS.labels("order-service", request.method, request.path, str(response.status_code)).inc()
    LATENCY.labels("order-service", request.path).observe(time.time() - getattr(request, "_started_at", time.time()))
    return response

@app.get("/health")
def health():
    return jsonify(status="ok", service="order-service")

@app.get("/api/orders")
def list_orders():
    conn = db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, product_id, product_name, quantity, unit_price, total, created_at FROM orders ORDER BY id DESC")
        rows = cur.fetchall()
        for row in rows:
            row["unit_price"] = float(row["unit_price"])
            row["total"] = float(row["total"])
            row["created_at"] = row["created_at"].isoformat()
        return jsonify(rows)
    finally:
        conn.close()

@app.post("/api/orders")
def create_order():
    payload = request.get_json(silent=True) or {}
    try:
        product_id = int(payload.get("product_id", 0))
        quantity = int(payload.get("quantity", 0))
    except (TypeError, ValueError):
        return jsonify(error="product_id and quantity must be integers"), 400
    if product_id <= 0 or quantity <= 0:
        return jsonify(error="product_id and quantity must be positive"), 400

    product_url = os.getenv("PRODUCT_SERVICE_URL", "http://127.0.0.1:5001")
    try:
        response = requests.get(f"{product_url}/api/products/{product_id}", timeout=3)
        if response.status_code == 404:
            return jsonify(error="Product not found"), 404
        response.raise_for_status()
        product = response.json()
    except requests.RequestException:
        return jsonify(error="Product service unavailable"), 503

    if product["stock"] < quantity:
        return jsonify(error="Insufficient stock"), 409

    total = round(float(product["price"]) * quantity, 2)
    conn = db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO orders (product_id, product_name, quantity, unit_price, total) VALUES (%s,%s,%s,%s,%s)",
            (product_id, product["name"], quantity, product["price"], total),
        )
        conn.commit()
        order_id = cur.lastrowid
        return jsonify(id=order_id, product=product["name"], quantity=quantity, total=total), 201
    finally:
        conn.close()

@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5002")))
