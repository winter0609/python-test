import os
from urllib.parse import urlparse

import pytest

from api.mind_haven import MindHavenApi


def pytest_addoption(parser):
    group = parser.getgroup("mind-haven")
    group.addoption(
        "--run-mind-haven",
        action="store_true",
        help="run opt-in integration tests against Mind Haven",
    )
    group.addoption(
        "--allow-mind-haven-writes",
        action="store_true",
        help="allow integration tests to create a dedicated mock-login user",
    )


def pytest_collection_modifyitems(config, items):
    integration_enabled = config.getoption("--run-mind-haven") or (
        os.getenv("MIND_HAVEN_TEST_ENABLED") == "1"
    )
    writes_enabled = config.getoption("--allow-mind-haven-writes") or (
        os.getenv("MIND_HAVEN_TEST_ALLOW_WRITES") == "1"
    )

    for item in items:
        if item.get_closest_marker("mind_haven") and not integration_enabled:
            item.add_marker(
                pytest.mark.skip(reason="pass --run-mind-haven to enable API tests")
            )
        if item.get_closest_marker("mind_haven_write") and not writes_enabled:
            item.add_marker(
                pytest.mark.skip(
                    reason="pass --allow-mind-haven-writes to permit test-account creation"
                )
            )


@pytest.fixture(scope="session")
def mind_haven_api():
    return MindHavenApi()


@pytest.fixture(scope="session")
def mind_haven_write_guard(mind_haven_api, pytestconfig):
    writes_enabled = pytestconfig.getoption("--allow-mind-haven-writes") or (
        os.getenv("MIND_HAVEN_TEST_ALLOW_WRITES") == "1"
    )
    if not writes_enabled:
        pytest.skip("explicit write-test authorization is required")

    if os.getenv("MIND_HAVEN_TEST_DB_ISOLATED") != "1":
        pytest.fail(
            "set MIND_HAVEN_TEST_DB_ISOLATED=1 only after configuring a separate test database",
            pytrace=False,
        )

    host = urlparse(mind_haven_api.base_url).hostname
    if host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("write tests are restricted to a loopback service URL", pytrace=False)


@pytest.fixture(scope="session")
def mind_haven_student_token(mind_haven_api, pytestconfig, request):
    configured_token = os.getenv("MIND_HAVEN_TEST_TOKEN")
    if configured_token:
        return configured_token

    writes_enabled = pytestconfig.getoption("--allow-mind-haven-writes") or (
        os.getenv("MIND_HAVEN_TEST_ALLOW_WRITES") == "1"
    )
    if not writes_enabled:
        pytest.skip(
            "set MIND_HAVEN_TEST_TOKEN or allow creation of the dedicated test account"
        )

    request.getfixturevalue("mind_haven_write_guard")
    code = os.getenv("MIND_HAVEN_TEST_CODE", "pytestdemo-local-student")
    response = mind_haven_api.login(code, "pytestDemo local student")
    assert response.status_code == 200
    payload = response.json()
    assert payload.get("code") == 200, payload
    token = payload.get("data", {}).get("token")
    assert token, payload
    return token
