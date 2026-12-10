import pytest


pytestmark = pytest.mark.mind_haven


def test_student_can_read_own_user_info(mind_haven_api, mind_haven_student_token):
    response = mind_haven_api.get_user_info(mind_haven_student_token)

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["data"] is not None


def test_student_cannot_access_admin_dashboard(
    mind_haven_api, mind_haven_student_token
):
    response = mind_haven_api.get_admin_dashboard(mind_haven_student_token)

    assert response.json()["code"] == 403


def test_mood_trend_rejects_non_positive_day_count(
    mind_haven_api, mind_haven_student_token
):
    response = mind_haven_api.get_mood_trend(mind_haven_student_token, days=0)

    assert response.json()["code"] == 400


def test_appointment_requires_counselor_and_schedule_ids(
    mind_haven_api, mind_haven_student_token
):
    response = mind_haven_api.create_appointment(
        mind_haven_student_token, appointment={}
    )

    assert response.json()["code"] == 400


def test_assessment_requires_a_scale_id(mind_haven_api, mind_haven_student_token):
    response = mind_haven_api.submit_assessment(
        mind_haven_student_token, assessment={"answers": []}
    )

    assert response.json()["code"] == 400


def test_mood_diary_rejects_score_above_allowed_range(
    mind_haven_api, mind_haven_student_token
):
    response = mind_haven_api.create_mood_diary(
        mind_haven_student_token,
        diary={"moodType": "HAPPY", "moodScore": 11},
    )

    assert response.json()["code"] == 400
