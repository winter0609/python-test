import pytest

from tests.support.checks import assert_response


pytestmark = [pytest.mark.mind_haven, pytest.mark.smoke]


def test_health_endpoint_reports_service_up(mind_haven_api):
    response = mind_haven_api.health()

    payload = assert_response(response, data_type=dict)
    assert payload["data"]["status"] == "UP"


def test_assessment_scale_list_returns_a_list(mind_haven_api):
    response = mind_haven_api.list_scales()

    payload = assert_response(response, data_type=list)
    assert all(isinstance(item, dict) for item in payload["data"])


def test_counselor_list_returns_a_list(mind_haven_api):
    response = mind_haven_api.list_counselors()

    payload = assert_response(response, data_type=list)
    assert all(isinstance(item, dict) for item in payload["data"])
