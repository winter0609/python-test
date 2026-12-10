import pytest

from tests.support.checks import assert_response


pytestmark = [pytest.mark.mind_haven, pytest.mark.auth]


PROTECTED_ENDPOINTS = [
    pytest.param("GET", "/api/auth/userinfo", id="user-info"),
    pytest.param("GET", "/api/admin/dashboard", id="admin-dashboard"),
    pytest.param("GET", "/api/mood/trend?days=7", id="mood-trend"),
    pytest.param("POST", "/api/counselor/appointment", id="appointment", marks=pytest.mark.mind_haven_write),
    pytest.param("POST", "/api/assessment/submit", id="assessment", marks=pytest.mark.mind_haven_write),
    pytest.param("POST", "/api/mood", id="mood-diary", marks=pytest.mark.mind_haven_write),
]


@pytest.mark.parametrize("method,path", PROTECTED_ENDPOINTS)
def test_protected_endpoint_rejects_missing_token(mind_haven_api, request, method, path):
    if method == "POST":
        request.getfixturevalue("mind_haven_write_guard")
    kwargs = {"json": {}} if method == "POST" else {}
    assert_response(mind_haven_api.request(method, path, **kwargs), code=401)


@pytest.mark.parametrize(
    "authorization", ["Bearer not-a-jwt", "Basic dGVzdDp0ZXN0"],
    ids=["malformed-bearer", "wrong-auth-scheme"],
)
@pytest.mark.parametrize(
    "path", ["/api/auth/userinfo", "/api/admin/dashboard", "/api/mood/trend?days=7"],
    ids=["user-info", "admin-dashboard", "mood-trend"],
)
def test_protected_reads_reject_invalid_credentials(mind_haven_api, path, authorization):
    assert_response(mind_haven_api.get(path, headers={"Authorization": authorization}), code=401)
