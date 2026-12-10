import pytest

from tests.support.checks import assert_response


pytestmark = [pytest.mark.mind_haven, pytest.mark.mind_haven_write, pytest.mark.validation]


@pytest.mark.parametrize(
    "payload",
    [{}, {"code": ""}, {"code": "   "}, {"code": None}],
    ids=["missing-code", "empty-code", "whitespace-code", "null-code"],
)
def test_login_rejects_missing_or_blank_code(mind_haven_api, mind_haven_write_guard, payload):
    assert_response(mind_haven_api.post("/api/auth/login", json=payload), code=400)


@pytest.mark.parametrize(
    "removed_fields,null_fields",
    [(("counselorId", "scheduleId"), ()), (("counselorId",), ()), (("scheduleId",), ()), ((), ("counselorId", "scheduleId"))],
    ids=["missing-both-ids", "missing-counselor", "missing-schedule", "null-ids"],
)
@pytest.mark.parametrize("business_case", ["appointment"], indirect=True)
def test_appointment_requires_both_identifiers(
    mind_haven_api, mind_haven_student_token, mind_haven_write_guard,
    business_case, removed_fields, null_fields,
):
    payload = dict(business_case["payload"])
    assert {"counselorId", "scheduleId"} <= payload.keys(), "configure both valid appointment identifiers first"
    for field in removed_fields:
        del payload[field]
    for field in null_fields:
        payload[field] = None
    assert_response(mind_haven_api.create_appointment(mind_haven_student_token, payload), code=400)


@pytest.mark.parametrize(
    "mutation", ["empty-body", "missing-scale", "null-scale"],
    ids=["missing-body-fields", "missing-scale", "null-scale"],
)
@pytest.mark.parametrize("business_case", ["assessment"], indirect=True)
def test_assessment_requires_a_scale_identifier(
    mind_haven_api, mind_haven_student_token, mind_haven_write_guard, business_case, mutation
):
    payload = dict(business_case["payload"])
    assert "scaleId" in payload, "configure a valid assessment scale first"
    if mutation == "empty-body":
        payload = {}
    elif mutation == "missing-scale":
        del payload["scaleId"]
    else:
        payload["scaleId"] = None
    assert_response(mind_haven_api.submit_assessment(mind_haven_student_token, payload), code=400)


@pytest.mark.parametrize("score", [11, 100], ids=["above-upper-bound", "far-above-upper-bound"])
@pytest.mark.parametrize("business_case", ["mood"], indirect=True)
def test_mood_diary_rejects_score_above_allowed_range(
    mind_haven_api, mind_haven_student_token, mind_haven_write_guard, business_case, score
):
    payload = {**business_case["payload"], "moodScore": score}
    assert_response(
        mind_haven_api.create_mood_diary(mind_haven_student_token, payload),
        code=400,
    )
