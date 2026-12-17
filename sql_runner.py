"""Execute a .sql file on an open MySQL connection, one statement at a time."""

from pathlib import Path

import mysql.connector


_COMPOUND_END = {"IF", "LOOP", "WHILE", "REPEAT", "CASE"}


def _identifier_at(script, index):
    """Return the SQL word starting at index, and the index just after it."""
    end = index
    length = len(script)
    while end < length and (script[end].isalnum() or script[end] == "_"):
        end += 1
    return script[index:end], end


def _next_identifier(script, index):
    length = len(script)
    while index < length and script[index].isspace():
        index += 1
    if index < length and (script[index].isalnum() or script[index] == "_"):
        return _identifier_at(script, index)
    return "", index


def split_sql(script):
    """Split a script on semicolons that are not inside quotes, comments, or BEGIN blocks.

    Triggers, events and stored procedures keep the semicolons inside BEGIN ... END.
    END IF, END LOOP, END WHILE, END REPEAT and END CASE do not close that block.
    """
    statements = []
    current = []
    i = 0
    length = len(script)
    in_single = False
    in_double = False
    block_depth = 0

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
            if char == ";" and block_depth == 0:
                statement = "".join(current).strip()
                if statement:
                    statements.append(statement)
                current = []
                i += 1
                continue
            previous = script[i - 1] if i else ""
            at_word = char.isalnum() or char == "_"
            if at_word and not (previous.isalnum() or previous == "_"):
                word, _after = _identifier_at(script, i)
                upper = word.upper()
                if upper == "BEGIN":
                    block_depth += 1
                elif upper == "END":
                    following, _ignored = _next_identifier(script, i + len(word))
                    if following.upper() not in _COMPOUND_END:
                        block_depth = max(0, block_depth - 1)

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
