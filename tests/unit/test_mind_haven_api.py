import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from api.mind_haven import MindHavenApi


class FakeResponse:
    status_code = 200

    def json(self):
        return {"code": 200, "data": {"token": "test-token"}}


class FakeSession:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return FakeResponse()


class FalseyFakeSession(FakeSession):
    def __bool__(self):
        return False


def test_login_posts_mock_code_and_nickname_to_auth_endpoint():
    session = FakeSession()
    api = MindHavenApi("http://localhost:8080/", session=session)

    response = api.login("pytestdemo-student", "pytestdemo student")

    assert response.json()["data"]["token"] == "test-token"
    assert session.calls == [
        (
            "POST",
            "http://localhost:8080/api/auth/login",
            {
                "json": {
                    "code": "pytestdemo-student",
                    "nickname": "pytestdemo student",
                },
                "timeout": 10,
            },
        )
    ]


def test_authenticated_request_preserves_headers_and_adds_bearer_token():
    session = FakeSession()
    api = MindHavenApi("http://localhost:8080", session=session)

    api.get("/api/auth/userinfo", token="student-token", headers={"X-Test": "yes"})

    assert session.calls[0][2]["headers"] == {
        "X-Test": "yes",
        "Authorization": "Bearer student-token",
    }


def test_custom_timeout_is_forwarded_to_requests():
    session = FakeSession()
    api = MindHavenApi("http://localhost:8080", session=session, timeout=3)

    api.get("/health")

    assert session.calls[0][2]["timeout"] == 3


def test_environment_base_url_is_used_and_normalized(monkeypatch):
    session = FakeSession()
    monkeypatch.setenv("MIND_HAVEN_BASE_URL", "http://test-host:8080/")
    api = MindHavenApi(session=session)

    api.health()

    assert session.calls[0][1] == "http://test-host:8080/health"


def test_appointment_creation_sends_json_with_student_token():
    session = FakeSession()
    api = MindHavenApi("http://localhost:8080", session=session)

    api.create_appointment(
        "student-token",
        {"counselorId": 7, "scheduleId": 12, "consultType": "OFFLINE"},
    )

    assert session.calls[0] == (
        "POST",
        "http://localhost:8080/api/counselor/appointment",
        {
            "json": {
                "counselorId": 7,
                "scheduleId": 12,
                "consultType": "OFFLINE",
            },
            "headers": {"Authorization": "Bearer student-token"},
            "timeout": 10,
        },
    )


def test_falsey_custom_session_is_preserved():
    session = FalseyFakeSession()

    api = MindHavenApi("http://localhost:8080", session=session)
    api.health()

    assert api.session is session
    assert session.calls[0][0:2] == ("GET", "http://localhost:8080/health")


@pytest.mark.parametrize(
    ("method", "args", "kwargs", "expected_method", "path", "request_kwargs"),
    [
        ("list_scales", (), {}, "GET", "/api/assessment/scale/list", {}),
        ("list_counselors", (), {}, "GET", "/api/counselor/list", {}),
        (
            "get_user_info",
            ("student-token",),
            {},
            "GET",
            "/api/auth/userinfo",
            {"headers": {"Authorization": "Bearer student-token"}},
        ),
        (
            "get_mood_trend",
            ("student-token", 7),
            {},
            "GET",
            "/api/mood/trend",
            {
                "headers": {"Authorization": "Bearer student-token"},
                "params": {"days": 7},
            },
        ),
        (
            "submit_assessment",
            ("student-token", {"scaleId": 2, "answers": []}),
            {},
            "POST",
            "/api/assessment/submit",
            {
                "headers": {"Authorization": "Bearer student-token"},
                "json": {"scaleId": 2, "answers": []},
            },
        ),
        (
            "create_mood_diary",
            ("student-token", {"moodType": "CALM", "moodScore": 7}),
            {},
            "POST",
            "/api/mood",
            {
                "headers": {"Authorization": "Bearer student-token"},
                "json": {"moodType": "CALM", "moodScore": 7},
            },
        ),
        (
            "get_admin_dashboard",
            ("admin-token",),
            {},
            "GET",
            "/api/admin/dashboard",
            {"headers": {"Authorization": "Bearer admin-token"}},
        ),
    ],
)
def test_domain_methods_map_to_mind_haven_routes(
    method, args, kwargs, expected_method, path, request_kwargs
):
    session = FakeSession()
    api = MindHavenApi("http://localhost:8080", session=session)

    getattr(api, method)(*args, **kwargs)

    assert session.calls == [
        (
            expected_method,
            f"http://localhost:8080{path}",
            {**request_kwargs, "timeout": 10},
        )
    ]


@pytest.fixture
def echo_api():
    """A transport-only echo server, not a replacement for the business backend."""
    class EchoHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.respond()

        def do_POST(self):
            self.respond()

        def respond(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            parsed = urlsplit(self.path)
            document = {
                "path": parsed.path,
                "query": parse_qs(parsed.query),
                "authorization": self.headers.get("Authorization"),
                "body": json.loads(body) if body else None,
            }
            data = json.dumps(document).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), EchoHandler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        with requests.Session() as session:
            session.trust_env = False
            yield MindHavenApi(f"http://127.0.0.1:{server.server_port}", session=session)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_query_parameters_are_encoded_by_the_real_http_client(echo_api):
    payload = echo_api.get("/api/mood/trend", token="test-token", params={"days": 7}).json()
    assert payload["path"] == "/api/mood/trend"
    assert payload["query"] == {"days": ["7"]}
    assert payload["authorization"] == "Bearer test-token"


def test_unicode_login_payload_survives_json_serialization(echo_api):
    payload = echo_api.login("test-code", "测试学生").json()
    assert payload["body"] == {"code": "test-code", "nickname": "测试学生"}


def test_a_previous_bearer_token_does_not_leak_into_a_public_request(echo_api):
    headers = {"X-Test": "client-regression"}
    echo_api.get("/api/auth/userinfo", token="private-token", headers=headers)
    assert headers == {"X-Test": "client-regression"}
    assert echo_api.health().json()["authorization"] is None


@pytest.mark.parametrize("error", [requests.Timeout, requests.ConnectionError])
def test_transport_errors_are_propagated_instead_of_becoming_fake_successes(error):
    class FailingSession:
        def request(self, *args, **kwargs):
            raise error("test transport failure")

    api = MindHavenApi("http://localhost:8080", session=FailingSession())
    with pytest.raises(error):
        api.health()
