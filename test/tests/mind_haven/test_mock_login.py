import os

import pytest


pytestmark = [pytest.mark.mind_haven, pytest.mark.mind_haven_write]


def test_mock_login_returns_bearer_token(mind_haven_api, mind_haven_write_guard):
    code = os.getenv("MIND_HAVEN_TEST_CODE", "pytestdemo-local-student")
    response = mind_haven_api.login(code, "pytestDemo local student")

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["data"]["token"]
