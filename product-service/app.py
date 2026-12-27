import os
from flask import Flask, jsonify
import mysql.connector
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from prometheus_client.exposition import choose_encoder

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
    from flask import request
    request._started_at = __import__("time").time()

@app.after_request
def record_request(response):
    from flask import request
    import time
    endpoint = request.path
    REQUESTS.labels("product-service", request.method, endpoint, str(response.status_code)).inc()
    LATENCY.labels("product-service", endpoint).observe(time.time() - getattr(request, "_started_at", time.time()))
    return response

@app.get("/health")
def health():
    return jsonify(status="ok", service="product-service")

@app.get("/api/products")
def products():
    conn = db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, name, price, stock FROM products ORDER BY id")
        rows = cur.fetchall()
        for row in rows:
            row["price"] = float(row["price"])
        return jsonify(rows)
    finally:
        conn.close()

@app.get("/api/products/<int:product_id>")
def product(product_id):
    conn = db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, name, price, stock FROM products WHERE id=%s", (product_id,))
        row = cur.fetchone()
        if not row:
            return jsonify(error="Product not found"), 404
        row["price"] = float(row["price"])
        return jsonify(row)
    finally:
        conn.close()

@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5001")))
