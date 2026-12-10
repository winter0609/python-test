"""Remove local environment identifiers from exported test reports."""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def redact_text(value, prefixes):
    for prefix, replacement in sorted(prefixes, key=lambda pair: len(str(pair[0])), reverse=True):
        parts = re.split(r"[\\/]+", str(prefix).rstrip("\\/"))
        pattern = r"[\\/]+".join(re.escape(part) for part in parts)
        pattern += r"(?=$|[\\/\s'\"<>:),\]])"
        flags = re.I if re.match(r"^[A-Za-z]:", str(prefix)) else 0
        value = re.sub(pattern, lambda match: replacement, value, flags=flags)
    return re.sub(r"pytest-of-[^\\/\s'\"<>:),]+", "pytest-of-user", value)


def _clean_json(value, prefixes):
    if isinstance(value, str):
        return redact_text(value, prefixes)
    if isinstance(value, list):
        return [_clean_json(item, prefixes) for item in value]
    if isinstance(value, dict):
        result = {key: _clean_json(item, prefixes) for key, item in value.items()}
        if isinstance(result.get("labels"), list):
            result["labels"] = [
                label for label in result["labels"]
                if not isinstance(label, dict) or label.get("name") not in {"host", "thread"}
            ]
        return result
    return value


def sanitize_report(path, prefixes):
    path = Path(path)
    if path.suffix == ".json":
        document = json.loads(path.read_text(encoding="utf-8-sig"))
        path.write_text(json.dumps(_clean_json(document, prefixes), ensure_ascii=False, indent=2), encoding="utf-8")
    elif path.suffix == ".xml":
        tree = ET.parse(path)
        for element in tree.iter():
            element.attrib.pop("hostname", None)
            for key, value in element.attrib.items():
                element.set(key, redact_text(value, prefixes))
            for attribute in ("text", "tail"):
                value = getattr(element, attribute)
                if value:
                    setattr(element, attribute, redact_text(value, prefixes))
        tree.write(path, encoding="utf-8", xml_declaration=True)
    elif path.suffix in {".txt", ".csv"}:
        contents = path.read_text(encoding="utf-8")
        path.write_text(redact_text(contents, prefixes), encoding="utf-8")
