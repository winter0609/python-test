def assert_response(response, code=200, data_type=None):
    """Accept the project's business envelope without accepting HTTP 5xx errors."""
    allowed_statuses = {200, code} if 400 <= code < 500 else {200}
    assert response.status_code in allowed_statuses, (
        f"unexpected HTTP status: {response.status_code}; expected {sorted(allowed_statuses)}"
    )
    try:
        payload = response.json()
    except ValueError:
        raise AssertionError("response is not valid JSON") from None
    assert isinstance(payload, dict), "response envelope must be a JSON object"
    assert payload.get("code") == code, f"expected business code {code}"
    if data_type is not None:
        assert isinstance(payload.get("data"), data_type), (
            f"data must have type {data_type.__name__}"
        )
    return payload
