import os
import requests
from flask import Flask, render_template, request, redirect, url_for, flash
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "lab-only-change-this")
PRODUCT_URL = os.getenv("PRODUCT_SERVICE_URL", "http://127.0.0.1:5001")
ORDER_URL = os.getenv("ORDER_SERVICE_URL", "http://127.0.0.1:5002")
REQUESTS = Counter("http_requests_total", "HTTP requests", ["service", "method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request duration", ["service", "endpoint"])

@app.before_request
def start_timer():
    request._started_at = __import__("time").time()

@app.after_request
def record_request(response):
    import time
    REQUESTS.labels("frontend", request.method, request.path, str(response.status_code)).inc()
    LATENCY.labels("frontend", request.path).observe(time.time() - getattr(request, "_started_at", time.time()))
    return response

@app.get("/")
def index():
    try:
        products = requests.get(f"{PRODUCT_URL}/api/products", timeout=3).json()
        error = None
    except requests.RequestException:
        products, error = [], "Product service is temporarily unavailable."
    try:
        orders = requests.get(f"{ORDER_URL}/api/orders", timeout=3).json()
    except requests.RequestException:
        orders = []
    return render_template("index.html", products=products, orders=orders, error=error,
                           version=os.getenv("APP_VERSION", "dev"))

@app.post("/orders")
def place_order():
    try:
        response = requests.post(
            f"{ORDER_URL}/api/orders",
            json={"product_id": request.form.get("product_id"), "quantity": request.form.get("quantity")},
            timeout=5,
        )
        if response.status_code == 201:
            flash("Order created successfully.", "success")
        else:
            flash(response.json().get("error", "Could not create order."), "error")
    except requests.RequestException:
        flash("Order service is unavailable.", "error")
    return redirect(url_for("index"))

@app.get("/health")
def health():
    return {"status": "ok", "service": "frontend"}

@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
