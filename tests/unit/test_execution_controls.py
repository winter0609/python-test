"""Exercise the real pytest configuration in isolated child pytest runs."""

import csv
import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest


pytest_plugins = ["pytester"]
PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def isolated_project(pytester, monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("MIND_HAVEN_") or name == "PYTEST_ADDOPTS":
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    # Keep the generated INI ASCII: old iniconfig releases read it using the
    # Windows locale, which may be GBK even when the file was saved as UTF-8.
    monkeypatch.setenv("PYTHONPATH", str(PROJECT_ROOT))
    pytester.makeconftest((PROJECT_ROOT / "tests" / "conftest.py").read_text(encoding="utf-8"))
    config = (PROJECT_ROOT / "pytest.ini").read_text(encoding="utf-8")
    pytester.makeini(config.replace("testpaths = tests/", "testpaths = ."))
    return pytester


def test_default_run_skips_business_tests_and_exports_honest_counts(isolated_project):
    project = isolated_project
    project.makepyfile(
        """
        import pytest

        def test_offline():
            pass

        @pytest.mark.mind_haven
        def test_service():
            raise AssertionError('must not contact a service by default')

        @pytest.mark.mind_haven
        @pytest.mark.mind_haven_write
        def test_write():
            raise AssertionError('must not write by default')
        """
    )
    result = project.runpytest_subprocess(
        "-q", "--test-metrics=metrics.json", "--case-inventory=cases.csv", "--junitxml=junit.xml"
    )
    result.assert_outcomes(passed=1, skipped=2)
    document = json.loads((project.path / "metrics.json").read_text(encoding="utf-8"))
    assert document["summary"]["total"] == 3
    assert document["layers"]["business"]["passed"] == 0
    assert document["layers"]["business"]["skipped"] == 2
    junit = ET.parse(project.path / "junit.xml")
    assert all("hostname" not in element.attrib for element in junit.iter())
    assert str(project.path) not in (project.path / "junit.xml").read_text(encoding="utf-8")
    with (project.path / "cases.csv").open(encoding="utf-8-sig", newline="") as stream:
        assert len(list(csv.DictReader(stream))) == 3


@pytest.mark.parametrize("base_url,isolated", [("http://127.0.0.1:8080", False), ("https://example.org", True)])
def test_write_guard_blocks_before_any_service_request(isolated_project, monkeypatch, base_url, isolated):
    monkeypatch.setenv("MIND_HAVEN_BASE_URL", base_url)
    if isolated:
        monkeypatch.setenv("MIND_HAVEN_TEST_DB_ISOLATED", "1")
    isolated_project.makepyfile(
        """
        import pytest

        @pytest.mark.mind_haven
        @pytest.mark.mind_haven_write
        def test_guard(mind_haven_write_guard):
            raise AssertionError('guard should stop setup')
        """
    )
    result = isolated_project.runpytest_subprocess(
        "-q", "--run-mind-haven", "--allow-mind-haven-writes", "--tb=short"
    )
    result.assert_outcomes(errors=1)
    expected = "HTTP loopback URL" if isolated else "confirmed isolated test database"
    assert expected in result.stdout.str()


def test_student_login_is_reused_across_authenticated_scenarios(isolated_project, monkeypatch):
    monkeypatch.setenv("MIND_HAVEN_TEST_DB_ISOLATED", "1")
    isolated_project.makepyfile(
        """
        from types import SimpleNamespace
        import pytest

        login_calls = []

        @pytest.fixture(scope='session')
        def mind_haven_api():
            def login(*args):
                login_calls.append(args)
                return SimpleNamespace(status_code=200, json=lambda: {'code': 200, 'data': {'token': 'unit-token'}})
            return SimpleNamespace(base_url='http://127.0.0.1:8080', login=login)

        @pytest.mark.mind_haven
        def test_first(mind_haven_student_token):
            assert mind_haven_student_token == 'unit-token'
            assert len(login_calls) == 1

        @pytest.mark.mind_haven
        def test_second(mind_haven_student_token):
            assert mind_haven_student_token == 'unit-token'
            assert len(login_calls) == 1
        """
    )
    result = isolated_project.runpytest_subprocess(
        "-q", "--run-mind-haven", "--allow-mind-haven-writes"
    )
    result.assert_outcomes(passed=2)


def test_database_mode_requires_explicit_integration_and_write_flags(isolated_project):
    isolated_project.makepyfile("def test_probe(): pass")
    result = isolated_project.runpytest_subprocess("-q", "--run-mind-haven-db")
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    assert "requires integration and write tests enabled" in result.stderr.str()


@pytest.mark.parametrize("persisted", [True, False], ids=["row-created", "missing-persistence"])
def test_business_database_check_detects_missing_persistence(isolated_project, monkeypatch, persisted):
    project = isolated_project
    monkeypatch.setenv("MIND_HAVEN_TEST_DB_ISOLATED", "1")
    monkeypatch.setenv("MIND_HAVEN_TEST_TOKEN", "unit-token")
    cases = {"mood": {
        "payload": {"moodType": "HAPPY", "moodScore": 7},
        "db_check": {"query": "SELECT COUNT(*) FROM test_diary", "params": [], "expected_delta": 1},
    }}
    (project.path / "business.json").write_text(json.dumps(cases), encoding="utf-8")
    source = (PROJECT_ROOT / "tests" / "mind_haven" / "test_business_submissions.py").read_text(encoding="utf-8")
    probe = """
        from types import SimpleNamespace

        class CountDatabase:
            count = 0
            def cursor(self): return self
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def execute(self, query, params): pass
            def fetchall(self): return ((self.count,),)

        database = CountDatabase()

        @pytest.fixture(scope='session')
        def mind_haven_database():
            return database

        @pytest.fixture(scope='session')
        def mind_haven_api():
            def create_diary(token, body):
                database.count += PERSISTED
                return SimpleNamespace(status_code=200, json=lambda: {'code': 200, 'data': {}})
            return SimpleNamespace(base_url='http://127.0.0.1:8080', create_mood_diary=create_diary)
    """
    import textwrap
    project.makepyfile(test_business_submissions=source + "\n" + textwrap.dedent(probe).replace("PERSISTED", str(int(persisted))))
    result = project.runpytest_subprocess(
        "-q", "-k", "mood-diary-success", "--run-mind-haven", "--allow-mind-haven-writes",
        "--business-cases=business.json", "--run-mind-haven-db", "--test-metrics=metrics.json",
        "--tb=short",
    )
    result.assert_outcomes(passed=1 if persisted else 0, failed=0 if persisted else 1, deselected=2)
    if not persisted:
        assert "database row-count delta" in result.stdout.str()
    document = (project.path / "metrics.json").read_text(encoding="utf-8")
    assert "unit-token" not in document
    if persisted:
        assert json.loads(document)["cases"][0]["database_verified"] is True
