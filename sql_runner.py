"""Execute a .sql file on an open MySQL connection, one statement at a time."""

from pathlib import Path

import mysql.connector


def split_sql(script):
    """Split a script on semicolons that are not inside quotes or comments."""
    statements = []
    current = []
    i = 0
    length = len(script)
    in_single = False
    in_double = False

    while i < length:
        char = script[i]
        nxt = script[i + 1] if i + 1 < length else ""

        if not in_single and not in_double:
            if char == "-" and nxt == "-":
                i += 2
                while i < length and script[i] != "\n":
                    i += 1
                continue
            if char == "#":
                while i < length and script[i] != "\n":
                    i += 1
                continue
            if char == "/" and nxt == "*":
                i += 2
                while i + 1 < length and not (script[i] == "*" and script[i + 1] == "/"):
                    i += 1
                i += 2
                continue
            if char == ";":
                statement = "".join(current).strip()
                if statement:
                    statements.append(statement)
                current = []
                i += 1
                continue

        if in_single or in_double:
            if char == "\\":
                current.append(char)
                if nxt:
                    current.append(nxt)
                    i += 2
                else:
                    i += 1
                continue

        if char == "'" and not in_double:
            if in_single and nxt == "'":
                current.append("''")
                i += 2
                continue
            in_single = not in_single
        elif char == '"' and not in_single:
            if in_double and nxt == '"':
                current.append('""')
                i += 2
                continue
            in_double = not in_double

        current.append(char)
        i += 1

    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def execute_sql_file(connection, path):
    script = Path(path).read_text(encoding="utf-8")
    cursor = connection.cursor()
    try:
        for statement in split_sql(script):
            try:
                cursor.execute(statement)
            except mysql.connector.Error as exc:
                preview = " ".join(statement.split())[:240]
                raise mysql.connector.Error(
                    msg=f"{exc.msg} | SQL: {preview}",
                    errno=getattr(exc, "errno", None),
                    sqlstate=getattr(exc, "sqlstate", None),
                ) from exc
            if cursor.with_rows:
                cursor.fetchall()
    finally:
        cursor.close()
