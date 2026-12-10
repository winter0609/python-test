import csv
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

from api.mind_haven import MindHavenApi
from tests.support.checks import assert_response
from tests.support.privacy import sanitize_report
from tests.support.reporting import summarize_cases
from tests.support.settings import load_business_case, validate_write_target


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
        help="allow POST tests and creation of dedicated test records on loopback only",
    )
    group.addoption("--business-cases", help="UTF-8 JSON with valid business payloads")
    group.addoption(
        "--run-mind-haven-db", action="store_true",
        help="also verify row-count changes using a read-only MySQL connection",
    )
    group.addoption("--test-metrics", help="write execution statistics to a JSON file")
    group.addoption("--case-inventory", help="write selected test cases to a CSV file")


def pytest_configure(config):
    if config.getoption("--run-mind-haven-db"):
        enabled = config.getoption("--run-mind-haven") or os.getenv("MIND_HAVEN_TEST_ENABLED") == "1"
        writes = config.getoption("--allow-mind-haven-writes") or os.getenv("MIND_HAVEN_TEST_ALLOW_WRITES") == "1"
        if not (enabled and writes):
            raise pytest.UsageError("--run-mind-haven-db requires integration and write tests enabled")
    config._mind_haven_cases = {}
    config._mind_haven_start = time.perf_counter()
    config._mind_haven_started_at = datetime.now(timezone.utc).isoformat()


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
                    reason="pass --allow-mind-haven-writes to permit POST/write tests"
                )
            )


def pytest_collection_finish(session):
    rows = []
    for item in session.items:
        layer = (
            "business" if item.get_closest_marker("mind_haven")
            else "client" if item.path.name == "test_mind_haven_api.py"
            else "test_harness"
        )
        row = {
            "nodeid": item.nodeid, "layer": layer,
            "markers": sorted({marker.name for marker in item.iter_markers()} - {"skip", "parametrize"}),
            "phases": [],
        }
        session.config._mind_haven_cases[item.nodeid] = row
        rows.append({
            "nodeid": item.nodeid, "layer": layer,
            "markers": ";".join(row["markers"]),
            "writes": bool(item.get_closest_marker("mind_haven_write")),
        })
    target = session.config.getoption("--case-inventory")
    if target:
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["nodeid", "layer", "markers", "writes"])
            writer.writeheader()
            writer.writerows(rows)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    result = yield
    report = result.get_result()
    case = item.config._mind_haven_cases.get(item.nodeid)
    if case is not None:
        case["phases"].append({
            "phase": report.when, "outcome": report.outcome,
            "duration_seconds": report.duration,
        })
        if report.when == "call" and "database_verified" in dict(report.user_properties):
            case["database_verified"] = dict(report.user_properties)["database_verified"] == "true"


def pytest_sessionfinish(session, exitstatus):
    target = session.config.getoption("--test-metrics")
    if not target:
        return
    cases = list(session.config._mind_haven_cases.values())
    summary = summarize_cases(cases)
    layers = {
        layer: summarize_cases([case for case in cases if case["layer"] == layer])
        for layer in sorted({case["layer"] for case in cases})
    }
    document = {
        "started_at_utc": session.config._mind_haven_started_at,
        "wall_seconds": time.perf_counter() - session.config._mind_haven_start,
        "exit_code": int(exitstatus),
        "collection_only": bool(session.config.getoption("collectonly")),
        "summary": summary, "layers": layers, "cases": cases,
    }
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")


@pytest.hookimpl(trylast=True)
def pytest_unconfigure(config):
    # This hook runs after JUnit and Allure finish writing their reports.
    prefixes = [
        (Path(config.rootpath), "<project>"),
        (Path(__file__).resolve().parents[1], "<project>"),
        (Path.home(), "<home>"),
        (Path(tempfile.gettempdir()), "<temp>"),
        (Path(sys.prefix), "<python-env>"),
        (Path(sys.base_prefix), "<python>"),
    ]
    paths = {
        Path(value) for value in (
            config.getoption("--test-metrics", default=None),
            config.getoption("--case-inventory", default=None),
            config.getoption("xmlpath", default=None),
        ) if value
    }
    allure_directory = config.getoption("allure_report_dir", default=None)
    if allure_directory:
        for pattern in ("*-result.json", "*-container.json", "*-attachment.txt"):
            paths.update(Path(allure_directory).glob(pattern))
    for path in paths:
        if path.is_file():
            sanitize_report(path, prefixes)


@pytest.fixture(scope="session")
def mind_haven_api():
    with requests.Session() as session:
        session.trust_env = False
        session.max_redirects = 0
        yield MindHavenApi(session=session)


@pytest.fixture(scope="session")
def mind_haven_write_guard(mind_haven_api, pytestconfig):
    writes_enabled = pytestconfig.getoption("--allow-mind-haven-writes") or (
        os.getenv("MIND_HAVEN_TEST_ALLOW_WRITES") == "1"
    )
    if not writes_enabled:
        pytest.skip("explicit write-test authorization is required")

    try:
        validate_write_target(
            mind_haven_api.base_url,
            isolated=os.getenv("MIND_HAVEN_TEST_DB_ISOLATED") == "1",
        )
    except ValueError as error:
        pytest.fail(str(error), pytrace=False)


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
    payload = assert_response(response, data_type=dict)
    token = payload.get("data", {}).get("token")
    assert isinstance(token, str) and token.strip(), "login did not return a token"
    return token


@pytest.fixture(scope="session")
def mind_haven_admin_token():
    token = os.getenv("MIND_HAVEN_ADMIN_TOKEN")
    if not token:
        pytest.skip("set MIND_HAVEN_ADMIN_TOKEN for administrator success scenarios")
    return token


@pytest.fixture
def business_case(request, pytestconfig):
    path = pytestconfig.getoption("--business-cases") or os.getenv("MIND_HAVEN_BUSINESS_CASES")
    if not path:
        pytest.skip("supply --business-cases with valid test-environment payloads")
    try:
        case = load_business_case(path, request.param)
    except ValueError as error:
        pytest.fail(str(error), pytrace=False)
    if case is None:
        pytest.skip(f"no {request.param} payload configured")
    return case


@pytest.fixture(scope="session")
def mind_haven_database(mind_haven_write_guard):
    try:
        import pymysql
    except ImportError:
        pytest.fail("install requirements-db.txt to run database checks", pytrace=False)
    required = ("MIND_HAVEN_DB_NAME", "MIND_HAVEN_DB_USER", "MIND_HAVEN_DB_PASSWORD")
    if any(name not in os.environ for name in required):
        pytest.fail("set MIND_HAVEN_DB_NAME, MIND_HAVEN_DB_USER and MIND_HAVEN_DB_PASSWORD", pytrace=False)
    try:
        connection = pymysql.connect(
            host=os.getenv("MIND_HAVEN_DB_HOST", "127.0.0.1"),
            port=int(os.getenv("MIND_HAVEN_DB_PORT", "3306")),
            user=os.environ["MIND_HAVEN_DB_USER"],
            password=os.environ["MIND_HAVEN_DB_PASSWORD"],
            database=os.environ["MIND_HAVEN_DB_NAME"],
            connect_timeout=5, read_timeout=5, write_timeout=5,
            charset="utf8mb4", autocommit=True,
        )
    except Exception:
        pytest.fail("cannot connect to the configured test database", pytrace=False)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            cursor.execute("SET SESSION MAX_EXECUTION_TIME = 5000")
        yield connection
    finally:
        connection.close()
