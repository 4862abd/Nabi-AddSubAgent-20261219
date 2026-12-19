from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from holidays import country_holidays

from app.integrations.google_calendar import CalendarDay, calendar_days


KST = timezone(timedelta(hours=9))
DAY = timedelta(days=1)
WINDOW = 90
MAX_LEAVE_DAYS = 5
MAX_SUGGESTIONS = 5


def leave_window() -> tuple[date, date]:
    """First and last selectable dates in Korean time, both inclusive."""
    today = datetime.now(KST).date()
    return today + DAY, today + WINDOW * DAY


@dataclass(frozen=True)
class LeaveSuggestion:
    day: date
    end_day: date
    leave_days: int
    first: date
    last: date
    existing_days: int = 0
    before: float = 0
    after: float = 0

    @property
    def length(self) -> float:
        # first and last bound the full days. Only the adjoining edges can be partial.
        return (self.last - self.first).days + 1 + self.before + self.after

    @property
    def rest_start(self) -> date:
        return self.first - DAY if self.before else self.first

    @property
    def rest_end(self) -> date:
        return self.last + DAY if self.after else self.last

    @property
    def existing_leave(self) -> str:
        parts = []
        if self.existing_days:
            parts.append(f"휴가 {self.existing_days}일")
        for part, amount in (("오후", self.before), ("오전", self.after)):
            if amount:
                kind = "반차" if amount == 0.5 else "반반차"
                parts.append(f"{part} {kind} {amount:g}일")
        return "기존 " + " · ".join(parts) + " 포함" if parts else ""

    def option(self) -> dict:
        weekday = "월화수목금토일"[self.day.weekday()]
        period = f"{self.rest_start} ~ {self.rest_end}" if self.length > 1 else str(self.day)
        note = self.existing_leave
        return {
            "date": self.day.isoformat(), "end_date": self.end_day.isoformat(),
            "weekday": weekday, "rest_start": self.rest_start.isoformat(), "rest_end": self.rest_end.isoformat(),
            "leave_days": self.leave_days, "days": self.length,
            "existing_leave": note,
            "label": (f"{self.day}({weekday}) 시작 · 신규 연차 {self.leave_days}일 · 총 {self.length:g}일 휴식 ({period})"
                      + (f"\n{note}" if note else "")),
        }


def preferred_duration(options: list[LeaveSuggestion]) -> LeaveSuggestion:
    return max(options, key=lambda item: (item.length / item.leave_days, item.length))


def _durations(
    day: date, end: date, rest_days: set[date], existing: set[date],
    events: dict[date, CalendarDay],
) -> list[LeaveSuggestion]:
    first = day
    existing_days = 0
    while first - DAY in rest_days:
        first -= DAY
        if first in existing:
            existing_days += 1
    # Only the afternoon before and morning after touch the continuous break.
    previous = events.get(first - DAY)
    before = previous.afternoon if previous else 0

    options = []
    workday = day
    for count in range(1, MAX_LEAVE_DAYS + 1):
        if workday >= end or workday in events:
            break
        last = workday
        while last + DAY in rest_days:
            last += DAY
            if last in existing:
                existing_days += 1
        following = events.get(last + DAY)
        after = following.morning if following else 0
        options.append(LeaveSuggestion(day, workday, count, first, last, existing_days, before, after))
        workday = last + DAY
    return options


def _leave_tips(events: dict[date, CalendarDay]) -> list[str]:
    tips = []
    for day, event in sorted(events.items()):
        if event.full_leave or not event.unspecified:
            continue
        if event.unspecified == 0.5:
            tips.append(f"{day} · 반차를 한 번 더 추가하면 하루를 쉴 수 있어요.")
        else:
            tips.append(f"{day} · 반반차를 반차나 하루 휴가로 변경해 보세요.")
    return tips


def recommend_leave(
    excluded: Iterable[str] = (), *, selected: str | None = None,
) -> tuple[list[LeaveSuggestion], list[str]]:
    """Return start dates or durations, and advisory notes for the initial list only."""
    start, last = leave_window()
    end = last + DAY
    if selected and not start <= date.fromisoformat(selected) <= last:
        return [], []

    calendar = country_holidays("KR", years={start.year, end.year}, observed=True)
    window = [start + i * DAY for i in range(WINDOW)]
    holidays = {day for day in window if day.weekday() >= 5 or day in calendar}
    events = calendar_days(start, end)
    existing = {day for day, event in events.items() if event.full_leave}
    # An ordinary event interrupts a holiday. A leave entry on the same day takes precedence.
    blocked = {day for day, event in events.items()
               if not (event.full_leave or event.morning or event.afternoon or event.unspecified)}
    rest_days = (holidays - blocked) | existing
    existing_workdays = existing - holidays
    skipped = set(excluded)
    by_length: dict[float, LeaveSuggestion] = {}
    for day in window:
        if day in holidays or day in events or day.isoformat() in skipped:
            continue
        if selected and day.isoformat() != selected:
            continue
        options = _durations(day, end, rest_days, existing_workdays, events)
        if selected:
            return options, []
        suggestion = preferred_duration(options)
        by_length.setdefault(suggestion.length, suggestion)
    ranked = [by_length[length] for length in sorted(by_length, reverse=True)[:MAX_SUGGESTIONS]]
    return ranked, [] if selected else _leave_tips(events)
