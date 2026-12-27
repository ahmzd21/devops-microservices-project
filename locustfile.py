from locust import HttpUser, task, between

class ShopUser(HttpUser):
    wait_time = between(0.2, 1.0)

    # "/" makes the frontend call BOTH product-service and order-service.
    @task
    def browse_homepage(self):
        self.client.get("/")
