import json
import xml.etree.ElementTree as ET

import pytest

from tests.support.privacy import redact_text, sanitize_report


PREFIXES = [(r"D:\private-work\project", "<project>"), (r"C:\Users\private-user", "<home>")]


@pytest.mark.parametrize(
    "value",
    [
        r"D:\private-work\project\tests\test_api.py",
        r"D:\\private-work\\project\\tests\\test_api.py",
        "D:/private-work/project/tests/test_api.py",
    ],
)
def test_report_paths_hide_the_machine_prefix_but_keep_the_test_location(value):
    cleaned = redact_text(value, PREFIXES)
    assert "private-work" not in cleaned
    assert "<project>" in cleaned
    assert "test_api.py" in cleaned


def test_redaction_does_not_replace_a_different_directory_with_the_same_prefix():
    value = r"D:\private-work\project-other\test.py"
    assert redact_text(value, PREFIXES) == value


def test_home_directory_is_removed_from_captured_process_output():
    value = r"running under C:\Users\private-user\AppData\Local\Temp\pytest"
    assert "private-user" not in redact_text(value, PREFIXES)


def test_pytest_temporary_directory_does_not_retain_a_username():
    value = r"<temp>\pytest-of-private-user\pytest-1\test_api.py"
    cleaned = redact_text(value, PREFIXES)
    assert "private-user" not in cleaned
    assert "pytest-1" in cleaned
    assert "test_api.py" in cleaned


def test_posix_paths_are_also_redacted():
    assert redact_text("/home/runner/project/tests/test_api.py", [("/home/runner/project", "<project>")]) == "<project>/tests/test_api.py"


def test_allure_report_removes_host_and_thread_labels_and_keeps_the_result(tmp_path):
    path = tmp_path / "case-result.json"
    path.write_text(json.dumps({
        "status": "passed", "start": 123,
        "labels": [{"name": "host", "value": "private-pc"}, {"name": "thread", "value": "900-thread"}, {"name": "suite", "value": "api"}],
        "statusDetails": {"trace": r"D:\private-work\project\tests\test_api.py"},
    }), encoding="utf-8")
    sanitize_report(path, PREFIXES)
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["status"] == "passed"
    assert document["start"] == 123
    assert document["labels"] == [{"name": "suite", "value": "api"}]
    assert "private-work" not in path.read_text(encoding="utf-8")


def test_junit_report_removes_hostname_without_changing_test_counts(tmp_path):
    path = tmp_path / "junit.xml"
    path.write_text('<testsuites><testsuite hostname="private-pc" tests="2" failures="1"><testcase><failure>D:\\private-work\\project\\tests\\test_api.py</failure></testcase></testsuite></testsuites>', encoding="utf-8")
    sanitize_report(path, PREFIXES)
    suite = ET.parse(path).getroot().find("testsuite")
    assert suite.attrib == {"tests": "2", "failures": "1"}
    assert "private-work" not in path.read_text(encoding="utf-8")


def test_report_cleanup_is_idempotent_for_log_attachments(tmp_path):
    path = tmp_path / "captured-attachment.txt"
    path.write_text(r"C:\Users\private-user\Temp\pytest: 2 passed", encoding="utf-8")
    sanitize_report(path, PREFIXES)
    first = path.read_text(encoding="utf-8")
    sanitize_report(path, PREFIXES)
    assert path.read_text(encoding="utf-8") == first
    assert "2 passed" in first
    assert "private-user" not in first
