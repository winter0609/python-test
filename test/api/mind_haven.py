import os

import requests


class MindHavenApi:
    def __init__(self, base_url=None, session=None, timeout=10):
        configured_url = base_url or os.getenv(
            "MIND_HAVEN_BASE_URL", "http://127.0.0.1:8080"
        )
        self.base_url = configured_url.rstrip("/")
        self.session = session if session is not None else requests.Session()
        self.timeout = timeout

    def request(self, method, path, token=None, **kwargs):
        headers = dict(kwargs.pop("headers", {}) or {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if headers:
            kwargs["headers"] = headers
        kwargs.setdefault("timeout", self.timeout)
        return self.session.request(
            method.upper(), f"{self.base_url}/{path.lstrip('/')}", **kwargs
        )

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def put(self, path, **kwargs):
        return self.request("PUT", path, **kwargs)

    def login(self, code, nickname="pytestDemo test user"):
        return self.post(
            "/api/auth/login",
            json={"code": code, "nickname": nickname},
        )

    def health(self):
        return self.get("/health")

    def get_user_info(self, token):
        return self.get("/api/auth/userinfo", token=token)

    def list_scales(self):
        return self.get("/api/assessment/scale/list")

    def list_counselors(self):
        return self.get("/api/counselor/list")

    def get_admin_dashboard(self, token):
        return self.get("/api/admin/dashboard", token=token)

    def get_mood_trend(self, token, days):
        return self.get("/api/mood/trend", token=token, params={"days": days})

    def create_appointment(self, token, appointment):
        return self.post(
            "/api/counselor/appointment", token=token, json=appointment
        )

    def submit_assessment(self, token, assessment):
        return self.post("/api/assessment/submit", token=token, json=assessment)

    def create_mood_diary(self, token, diary):
        return self.post("/api/mood", token=token, json=diary)
