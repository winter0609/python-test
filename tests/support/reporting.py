def summarize_cases(cases):
    summary = dict.fromkeys(("total", "passed", "failed", "skipped", "errors", "not_run"), 0)
    for case in cases:
        phases = case["phases"]
        if any(p["outcome"] == "failed" and p["phase"] != "call" for p in phases):
            outcome = "errors"
        elif any(p["outcome"] == "failed" for p in phases):
            outcome = "failed"
        elif any(p["outcome"] == "skipped" for p in phases):
            outcome = "skipped"
        elif any(p["phase"] == "call" and p["outcome"] == "passed" for p in phases):
            outcome = "passed"
        else:
            outcome = "not_run"
        case["outcome"] = outcome
        case["duration_seconds"] = sum(p["duration_seconds"] for p in phases)
        summary["total"] += 1
        summary[outcome] += 1
    return summary
