import json
from pathlib import Path
from urllib.parse import urlsplit


def validate_write_target(base_url, isolated):
    parsed = urlsplit(base_url)
    if not isolated:
        raise ValueError("write tests require a confirmed isolated test database")
    if (
        parsed.scheme not in {"http", "https"}
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("write tests require an HTTP loopback URL without credentials")


def load_business_case(path, name):
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        raise ValueError("cannot read business cases; provide an existing UTF-8 JSON file") from None
    if not isinstance(document, dict):
        raise ValueError("business cases must be a JSON object")
    if name not in document:
        return None
    case = document[name]
    if (
        not isinstance(case, dict)
        or not isinstance(case.get("payload"), dict)
        or not case["payload"]
    ):
        raise ValueError(f"{name} must contain a nonempty payload object")
    return case
