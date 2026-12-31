"""Validate a single text-only OpenCode run against the controller's answer."""

import json
import re


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _reject_constant(_):
    raise ValueError


def _parse(text, code):
    try:
        return json.loads(text, object_pairs_hook=_unique, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise ValueError(code) from None


def loopback_denied(events):
    """Recognize a single local OpenCode transport error, never echo CLI text."""
    try:
        with events.open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            return False
        event = _parse(raw.decode("utf-8"), "invalid_event")
        return (isinstance(event, dict) and event.get("type") == "error"
                and isinstance(event.get("error"), dict)
                and isinstance(event["error"].get("message"), str)
                and "Transport: EACCES: Unable to connect" in event["error"]["message"])
    except (OSError, ValueError):
        return False


def _check_body(text, marker, ids):
    if marker is not None:
        # A marker, if requested, is a separate trailer after the payload.
        lines = text.splitlines()
        if not isinstance(marker, str) or not marker.strip() or lines[-1] != marker:
            raise ValueError("missing_marker")
        text = "\n".join(lines[:-1])
        if not text.strip():
            raise ValueError("empty_body")
    if ids:
        if (not isinstance(ids, list) or not all(isinstance(i, str) and i.strip() for i in ids)
                or len(set(ids)) != len(ids) or any(not line.strip() for line in text.splitlines())):
            raise ValueError("invalid_rows")
        rows = _parse(text, "invalid_rows")
        if (not isinstance(rows, list) or len(rows) != len(ids)
                or any(not isinstance(row, dict) or row.get("id") != i for row, i in zip(rows, ids))):
            raise ValueError("row_mismatch")


def verify(raw: bytes, expected: str, marker: str | None = None,
           ids: list[str] | None = None) -> dict:
    """Return only the session and observed stop event. Never include reply or usage."""
    if not isinstance(raw, bytes) or not isinstance(expected, str) or not expected.strip():
        raise ValueError("invalid_input")
    try:
        lines = raw.decode("utf-8-sig").split("\n")
    except UnicodeError:
        raise ValueError("invalid_event") from None
    session = terminal = None
    chunks = []
    for line in lines:
        if not line.strip():
            continue
        event = _parse(line, "invalid_event")
        if not isinstance(event, dict) or terminal is not None or event.get("error") is not None:
            raise ValueError("invalid_event")
        kind, sid, part = event.get("type"), event.get("sessionID"), event.get("part", {})
        if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
            raise ValueError("invalid_session")
        if not isinstance(part, dict) or part.get("sessionID", sid) != sid or part.get("error") is not None:
            raise ValueError("invalid_part")
        if session is None:
            if kind != "step_start":
                raise ValueError("missing_start")
            session = sid
        elif sid != session:
            raise ValueError("session_mismatch")
        elif kind == "text" and isinstance(part.get("text"), str):
            chunks.append(part["text"])
        elif kind == "step_finish":
            if part.get("reason") != "stop":
                raise ValueError("incomplete_finish")
            terminal = dict(type=kind, sessionID=sid, part=dict(reason=part["reason"]))
        else:
            raise ValueError("unexpected_event")
    if terminal is None:
        raise ValueError("missing_finish")
    if "".join(chunks) != expected:
        raise ValueError("text_mismatch")
    _check_body(expected, marker, ids)
    return dict(session_id=session, terminal_event=terminal)
