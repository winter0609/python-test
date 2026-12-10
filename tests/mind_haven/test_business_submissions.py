import pytest

from tests.support.checks import assert_response
from tests.support.database import read_count


pytestmark = [pytest.mark.mind_haven, pytest.mark.mind_haven_write, pytest.mark.business_flow]


@pytest.mark.parametrize(
    "business_case,method",
    [("appointment", "create_appointment"), ("assessment", "submit_assessment"), ("mood", "create_mood_diary")],
    indirect=["business_case"],
    ids=["appointment-success", "assessment-success", "mood-diary-success"],
)
def test_valid_business_submission(
    mind_haven_api, mind_haven_student_token, mind_haven_write_guard,
    business_case, method, pytestconfig, request, record_property,
):
    """Use real environment fixtures; never guess IDs, answer formats or table names."""
    connection = None
    if pytestconfig.getoption("--run-mind-haven-db"):
        check = business_case.get("db_check")
        if not isinstance(check, dict) or not isinstance(check.get("query"), str):
            pytest.fail("each configured submission needs db_check.query in database mode", pytrace=False)
        params = check.get("params", [])
        delta = check.get("expected_delta", 1)
        if not isinstance(params, list) or type(delta) is not int or delta <= 0:
            pytest.fail("db_check needs a params array and a positive integer expected_delta", pytrace=False)
        connection = request.getfixturevalue("mind_haven_database")
        before = read_count(connection, check["query"], params)

    expected = business_case.get("expected_data", {})
    assert isinstance(expected, dict), "expected_data must be an object of expected top-level data fields"
    payload = assert_response(
        getattr(mind_haven_api, method)(mind_haven_student_token, business_case["payload"])
    )
    if expected:
        assert isinstance(payload.get("data"), dict), "expected_data needs an object response"
        for name, value in expected.items():
            assert name in payload["data"], f"response data is missing field {name}"
            assert payload["data"][name] == value, f"response data mismatch for field {name}"

    if connection is not None:
        after = read_count(connection, check["query"], params)
        assert after - before == delta, "database row-count delta differs from the configured expectation"
    record_property("database_verified", str(connection is not None).lower())
