import pytest


pytestmark = pytest.mark.mind_haven


def test_health_endpoint_reports_service_up(mind_haven_api):
    response = mind_haven_api.health()

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["data"]["status"] == "UP"


def test_assessment_scale_list_returns_a_list(mind_haven_api):
    response = mind_haven_api.list_scales()

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert isinstance(payload["data"], list)


def test_counselor_list_returns_a_list(mind_haven_api):
    response = mind_haven_api.list_counselors()

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert isinstance(payload["data"], list)


def test_missing_token_cannot_read_user_info(mind_haven_api):
    response = mind_haven_api.get("/api/auth/userinfo")

    assert response.json()["code"] == 401


def test_blank_mock_login_code_is_rejected(mind_haven_api):
    response = mind_haven_api.post(
        "/api/auth/login", json={"code": " ", "nickname": "invalid test user"}
    )

    assert response.json()["code"] == 400
