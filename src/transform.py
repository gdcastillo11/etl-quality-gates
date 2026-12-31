"""Turn raw CSV text into typed values."""
import math
from datetime import datetime, timezone


def parse_value(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):  # float() accepts "nan" and "inf"
        raise ValueError("value must be finite")
    return value


def parse_timestamp(text: str) -> datetime:
    # Python 3.10 cannot read a trailing "Z", so swap in the offset
    stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("timestamp needs a time zone")
    return stamp.astimezone(timezone.utc)
