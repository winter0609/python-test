from tests.support.reporting import summarize_cases


def phase(when, outcome, duration=0.1):
    return {"phase": when, "outcome": outcome, "duration_seconds": duration}


def test_summary_counts_tests_once_and_separates_setup_errors_from_failures():
    cases = [
        {"phases": [phase("setup", "passed"), phase("call", "passed"), phase("teardown", "passed")]},
        {"phases": [phase("setup", "passed"), phase("call", "failed"), phase("teardown", "passed")]},
        {"phases": [phase("setup", "skipped"), phase("teardown", "passed")]},
        {"phases": [phase("setup", "failed"), phase("teardown", "passed")]},
        {"phases": []},
    ]
    summary = summarize_cases(cases)
    assert summary == {
        "total": 5, "passed": 1, "failed": 1, "skipped": 1, "errors": 1, "not_run": 1
    }
    assert [case["outcome"] for case in cases] == [
        "passed", "failed", "skipped", "errors", "not_run"
    ]
    assert round(cases[0]["duration_seconds"], 3) == 0.3


def test_teardown_failure_overrides_a_successful_call():
    cases = [{"phases": [phase("call", "passed"), phase("teardown", "failed")]}]
    summary = summarize_cases(cases)
    assert summary["errors"] == 1
    assert summary["passed"] == 0


def test_skipped_call_is_not_reported_as_a_pass():
    cases = [{"phases": [phase("setup", "passed"), phase("call", "skipped")]}]
    assert summarize_cases(cases)["skipped"] == 1


def test_no_tests_has_no_invented_success_rate():
    summary = summarize_cases([])
    assert summary["total"] == 0
    assert summary["passed"] == 0
