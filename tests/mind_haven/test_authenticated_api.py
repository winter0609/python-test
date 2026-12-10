import pytest

from tests.support.checks import assert_response


pytestmark = pytest.mark.mind_haven


@pytest.mark.business_flow
def test_student_can_read_own_user_info(mind_haven_api, mind_haven_student_token):
    payload = assert_response(
        mind_haven_api.get_user_info(mind_haven_student_token), data_type=dict
    )
    assert payload["data"], "user info must not be empty"


@pytest.mark.auth
def test_student_cannot_access_admin_dashboard(mind_haven_api, mind_haven_student_token):
    assert_response(mind_haven_api.get_admin_dashboard(mind_haven_student_token), code=403)


@pytest.mark.auth
def test_admin_can_access_dashboard(mind_haven_api, mind_haven_admin_token):
    payload = assert_response(mind_haven_api.get_admin_dashboard(mind_haven_admin_token))
    assert payload.get("data") is not None


@pytest.mark.business_flow
@pytest.mark.parametrize("days", [1, 7, 30], ids=["one-day", "one-week", "one-month"])
def test_mood_trend_accepts_positive_day_count(mind_haven_api, mind_haven_student_token, days):
    payload = assert_response(mind_haven_api.get_mood_trend(mind_haven_student_token, days))
    assert payload.get("data") is not None


@pytest.mark.validation
@pytest.mark.parametrize("days", [0, -1, -30], ids=["zero", "negative-one", "negative-month"])
def test_mood_trend_rejects_non_positive_day_count(mind_haven_api, mind_haven_student_token, days):
    assert_response(mind_haven_api.get_mood_trend(mind_haven_student_token, days), code=400)
