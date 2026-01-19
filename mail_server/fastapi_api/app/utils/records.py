from typing import Any, Dict


def serialize_row(row) -> Dict[str, Any]:
    return dict(row)


def rows_affected(result: str) -> int:
    try:
        return int(result.split()[-1])
    except (IndexError, ValueError):
        return 0
