"""Reconcile accepted commands with VeSync's periodically updated status."""

from dataclasses import dataclass, replace
from datetime import datetime

from .vesync import Change, Reading

STATUS_GRACE_SECONDS = 200


def _status_value(reading: Reading, field: str) -> int | str | None:
    if field == "workMode":
        return reading.mode
    # A dotted name is a field nested in an object field, as in `overlay`.
    parent, dot, child = field.partition(".")
    value = reading.fields.get(parent)
    if dot:
        value = value.get(child) if isinstance(value, dict) else None
    if child == "autoPreferenceType" and isinstance(value, str):
        return value.casefold()
    return value if type(value) in (int, str) else None


def _compare_value(field: str, value: int | str | None) -> int | str | None:
    # A running countdown changes its numeric value between the write and the poll.
    if field == "timerRemain" and type(value) is int:
        return value > 0
    return value


@dataclass(frozen=True)
class AcceptedValue:
    value: int | str
    previous: frozenset[int | str | None]
    at: datetime


class AcceptedSettings:
    def __init__(self) -> None:
        self._values: dict[str, AcceptedValue] = {}

    def __bool__(self) -> bool:
        return bool(self._values)

    def apply(self, change: Change, reading: Reading, at: datetime) -> None:
        for field, value in change.fields.items():
            old = _compare_value(field, _status_value(reading, field))
            accepted = _compare_value(field, value)
            pending = self._values.get(field)
            if old == accepted and pending is None:
                continue
            previous = frozenset((old,))
            if pending is not None:
                previous |= pending.previous
                earlier = _compare_value(field, pending.value)
                if earlier != accepted:
                    previous |= {earlier}
            self._values[field] = AcceptedValue(value, previous, at)

    def reconcile(self, reading: Reading) -> list[str]:
        """Return the accepted fields that expired while status still differed."""
        expired = []
        for field, pending in list(self._values.items()):
            actual = _compare_value(field, _status_value(reading, field))
            accepted = _compare_value(field, pending.value)
            age = reading.at.timestamp() - pending.at.timestamp()
            if age >= STATUS_GRACE_SECONDS:
                if actual != accepted:
                    expired.append(field)
            elif actual is None or actual in pending.previous:
                # This may be an older snapshot, including an intermediate setting
                # from a second command or a reversal back to the original setting.
                continue
            del self._values[field]
        return expired

    def overlay(self, reading: Reading) -> Reading:
        if not self._values:
            return reading
        fields = reading.fields.copy()
        for field, pending in self._values.items():
            parent, dot, child = field.partition(".")
            if dot:
                nested = fields.get(parent)
                fields[parent] = {
                    **(nested if isinstance(nested, dict) else {}),
                    child: pending.value,
                }
            else:
                fields[field] = pending.value
        return replace(reading, fields=fields)

    def accepted_at(self, field: str) -> datetime | None:
        pending = self._values.get(field)
        return pending.at if pending else None

    def pending(self) -> dict[str, datetime]:
        """Return when each held field was accepted."""
        return {field: pending.at for field, pending in self._values.items()}
