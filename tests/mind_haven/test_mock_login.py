import os

import pytest

from tests.support.checks import assert_response


pytestmark = [pytest.mark.mind_haven, pytest.mark.mind_haven_write, pytest.mark.auth]


def test_mock_login_returns_bearer_token(mind_haven_api, mind_haven_write_guard):
    code = os.getenv("MIND_HAVEN_TEST_CODE", "pytestdemo-local-student")
    response = mind_haven_api.login(code, "pytestDemo local student")

    payload = assert_response(response, data_type=dict)
    assert isinstance(payload["data"].get("token"), str)
    assert payload["data"]["token"].strip()
