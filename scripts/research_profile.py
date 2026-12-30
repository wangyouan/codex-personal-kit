"""Render the opt-in research role order using the installed version's schema. Offline."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"))
import delegate


def unique_fields(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError
    return result


def render(path, order):
    delegate.PREFERENCES = path
    previous, _ = delegate._preferences()
    if set(order) != set(delegate.PUBLIC):
        raise ValueError
    settings = {}
    if path.exists():
        settings = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_fields)
        if settings.get("public", {}) != previous:
            raise ValueError
    routes = {}
    for role, allowed in delegate.PUBLIC.items():
        candidates = order[role]
        if (not isinstance(candidates, list) or len(set(candidates)) != len(candidates)
                or not set(candidates).issubset(allowed)):
            raise ValueError
        routes[role] = [p for p in candidates if p in previous.get(role, allowed)]
        if not routes[role]:
            raise SystemExit(f"No overlap with existing preference for {role}. Review locally.")
    settings["public"] = routes
    return json.dumps(settings, indent=2)


if __name__ == "__main__":
    try:
        print(render(Path(sys.argv[1]), json.load(sys.stdin)))
    except (ValueError, OSError, TypeError, RecursionError):
        raise SystemExit("Invalid research profile or device preferences. Review locally.") from None
