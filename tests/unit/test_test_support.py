import json

import pytest
import requests

from tests.support.checks import assert_response
from tests.support.database import read_count, validate_count_query
from tests.support.settings import load_business_case, validate_write_target


def response(status, body):
    result = requests.Response()
    result.status_code = status
    result._content = json.dumps(body).encode()
    return result


def test_success_response_returns_the_business_payload():
    payload = {"code": 200, "data": [{"id": 1}]}
    assert assert_response(response(200, payload), data_type=list) == payload


@pytest.mark.parametrize("status", [200, 400])
def test_business_error_accepts_envelope_or_matching_http_status(status):
    assert assert_response(response(status, {"code": 400}), code=400)["code"] == 400


@pytest.mark.parametrize(
    "status,body,code,data_type",
    [
        (500, {"code": 400}, 400, None),
        (200, {"code": 200}, 400, None),
        (200, [], 200, None),
        (200, {"code": 200, "data": {}}, 200, list),
    ],
    ids=["server-error", "wrong-business-code", "non-object-envelope", "wrong-data-type"],
)
def test_invalid_responses_fail_without_dumping_sensitive_bodies(
    status, body, code, data_type
):
    with pytest.raises(AssertionError):
        assert_response(response(status, body), code=code, data_type=data_type)


def test_non_json_response_fails_with_an_assertion():
    result = response(200, {})
    result._content = b"<html>gateway error</html>"
    with pytest.raises(AssertionError, match="JSON"):
        assert_response(result)


@pytest.mark.parametrize(
    "url", ["http://localhost:8080", "http://127.0.0.1:8080", "http://[::1]:8080"]
)
def test_write_guard_accepts_an_isolated_loopback_environment(url):
    validate_write_target(url, isolated=True)


@pytest.mark.parametrize(
    "url,isolated",
    [
        ("https://example.org", True),
        ("http://127.0.0.1.example.org", True),
        ("http://localhost@remote.example.org", True),
        ("http://localhost:8080", False),
        ("ftp://localhost", True),
        ("http://name:password@localhost:8080", True),
    ],
)
def test_write_guard_rejects_nonlocal_or_unconfirmed_targets(url, isolated):
    with pytest.raises(ValueError):
        validate_write_target(url, isolated=isolated)


def test_business_case_loads_user_supplied_payload_without_modifying_it(tmp_path):
    path = tmp_path / "cases.json"
    case = {"payload": {"scaleId": 17, "answers": [{"id": 3, "value": 1}]}}
    path.write_text(json.dumps({"assessment": case}), encoding="utf-8")
    assert load_business_case(path, "assessment") == case
    assert load_business_case(path, "appointment") is None


@pytest.mark.parametrize(
    "document",
    [[], {"mood": []}, {"mood": {"payload": {}}}, {"mood": {"payload": []}}],
)
def test_business_case_rejects_invalid_configuration(tmp_path, document):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError):
        load_business_case(path, "mood")


def test_business_case_rejects_malformed_json_without_echoing_contents(tmp_path):
    path = tmp_path / "cases.json"
    path.write_text('{"private": "secret"', encoding="utf-8")
    with pytest.raises(ValueError, match="JSON") as error:
        load_business_case(path, "mood")
    assert "secret" not in str(error.value)


def test_database_count_query_accepts_a_parameterized_select():
    validate_count_query("SELECT COUNT(*) FROM appointment WHERE user_id = %s")


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM appointment",
        "SELECT COUNT(*) FROM appointment; DELETE FROM appointment",
        "SELECT COUNT(*) INTO OUTFILE '/tmp/x' FROM appointment",
        "SELECT COUNT(*) FROM appointment FOR UPDATE",
        "SELECT SLEEP(10)",
        "SELECT COUNT(*) FROM appointment -- hidden clause",
    ],
)
def test_database_queries_reject_mutations_and_unsupported_statements(query):
    with pytest.raises(ValueError):
        validate_count_query(query)


class CountConnection:
    def __init__(self, rows):
        self.rows = rows
        self.call = None

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params):
        self.call = (query, params)

    def fetchall(self):
        return self.rows


def test_database_count_binds_values_instead_of_formatting_sql():
    connection = CountConnection(((3,),))
    query = "SELECT COUNT(*) FROM appointment WHERE user_id = %s"
    assert read_count(connection, query, ["1 OR 1=1"]) == 3
    assert connection.call == (query, ("1 OR 1=1",))


@pytest.mark.parametrize("rows", [(), ((1,), (2,)), ((1, 2),), (("3",),), ((-1,),)])
def test_database_count_rejects_non_scalar_or_invalid_results(rows):
    with pytest.raises(AssertionError):
        read_count(CountConnection(rows), "SELECT COUNT(*) FROM appointment", [])
