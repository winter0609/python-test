import re


def validate_count_query(query):
    # This intentionally accepts only a small SELECT COUNT(*) subset. The database
    # connection must additionally use a read-only account and read-only session.
    if not isinstance(query, str) or not re.match(
        r"\s*SELECT\s+COUNT\s*\(\s*\*\s*\)\s+(?:AS\s+\w+\s+)?FROM\s+", query, re.I
    ):
        raise ValueError("database check must use SELECT COUNT(*) FROM ...")
    forbidden = r";|--|/\*|\*/|#|\b(?:INTO|OUTFILE|DUMPFILE|UPDATE|DELETE|INSERT|REPLACE|CALL|SLEEP|BENCHMARK|GET_LOCK|UNION|LOCK)\b"
    if re.search(forbidden, query, re.I):
        raise ValueError("database check contains an unsupported SQL statement")


def read_count(connection, query, params):
    validate_count_query(query)
    with connection.cursor() as cursor:
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
    assert len(rows) == 1 and len(rows[0]) == 1, "count query must return one scalar"
    value = rows[0][0]
    assert type(value) is int and value >= 0, "count query must return a nonnegative integer"
    return value
