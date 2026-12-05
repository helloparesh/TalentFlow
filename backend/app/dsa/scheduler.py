"""DSA interval scheduling engine for conflict-free automated interview booking."""

from __future__ import annotations

import heapq
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Iterable, Sequence


@dataclass(frozen=True, order=True)
class TimeInterval:
    start: datetime
    end: datetime


@dataclass(frozen=True)
class WeeklyWindow:
    day_of_week: int  # 0=Monday .. 6=Sunday
    start_time: time
    end_time: time


@dataclass(frozen=True)
class InterviewerSchedule:
    interviewer_id: int
    interviewer_name: str
    weekly_windows: Sequence[WeeklyWindow]
    busy_intervals: Sequence[TimeInterval]
    active_interview_count: int = 0


@dataclass(frozen=True)
class SuggestedSlot:
    interviewer_id: int
    interviewer_name: str
    start: datetime
    end: datetime


def merge_busy_intervals(intervals: Iterable[TimeInterval]) -> list[TimeInterval]:
    """Merge overlapping/adjacent busy intervals in O(B log B) time."""
    sorted_iv = sorted((iv for iv in intervals if iv.end > iv.start), key=lambda iv: (iv.start, iv.end))
    if not sorted_iv:
        return []

    merged: list[TimeInterval] = [sorted_iv[0]]
    for current in sorted_iv[1:]:
        last = merged[-1]
        if current.start <= last.end:
            merged[-1] = TimeInterval(start=last.start, end=max(last.end, current.end))
        else:
            merged.append(current)
    return merged


def has_conflict(merged_busy: Sequence[TimeInterval], start: datetime, end: datetime) -> bool:
    """Check if [start, end) overlaps any interval in `merged_busy` in O(log B) using binary search."""
    if end <= start or not merged_busy:
        return False

    starts = [iv.start for iv in merged_busy]
    idx = bisect_right(starts, start)

    # Check preceding interval that started <= start
    if idx > 0 and merged_busy[idx - 1].end > start:
        return True
    # Check next interval that starts > start
    if idx < len(merged_busy) and merged_busy[idx].start < end:
        return True
    return False


def find_available_slots(
    weekly_windows: Sequence[WeeklyWindow],
    busy_intervals: Sequence[TimeInterval],
    window_start: datetime,
    window_end: datetime,
    duration_minutes: int = 45,
    step_minutes: int = 30,
    max_slots: int = 10,
) -> list[TimeInterval]:
    """Find up to `max_slots` conflict-free slots inside weekly availability windows."""
    if duration_minutes <= 0 or window_end <= window_start:
        return []

    merged_busy = merge_busy_intervals(busy_intervals)
    by_day: dict[int, list[WeeklyWindow]] = {}
    for w in weekly_windows:
        by_day.setdefault(w.day_of_week, []).append(w)

    duration = timedelta(minutes=duration_minutes)
    step = timedelta(minutes=step_minutes)
    slots: list[TimeInterval] = []

    current_date = window_start.date()
    end_date = window_end.date()
    while current_date <= end_date and len(slots) < max_slots:
        day_windows = sorted(by_day.get(current_date.weekday(), ()), key=lambda w: w.start_time)
        for win in day_windows:
            day_start = datetime.combine(current_date, win.start_time)
            day_end = datetime.combine(current_date, win.end_time)
            cursor = max(day_start, window_start)

            # Align cursor to step boundary relative to day_start
            if cursor > day_start:
                offset_seconds = int((cursor - day_start).total_seconds())
                step_seconds = step_minutes * 60
                remainder = offset_seconds % step_seconds
                if remainder != 0:
                    cursor += timedelta(seconds=step_seconds - remainder)

            while cursor + duration <= min(day_end, window_end):
                slot_end = cursor + duration
                if not has_conflict(merged_busy, cursor, slot_end):
                    slots.append(TimeInterval(start=cursor, end=slot_end))
                    if len(slots) >= max_slots:
                        return slots
                cursor += step
        current_date += timedelta(days=1)

    return slots


def auto_assign_slot(
    interviewers: Sequence[InterviewerSchedule],
    window_start: datetime,
    window_end: datetime,
    duration_minutes: int = 45,
    step_minutes: int = 30,
    max_suggestions: int = 6,
) -> list[SuggestedSlot]:
    """Pick optimal slots across interviewers using a min-heap balancing earliest time & load."""
    heap: list[tuple[datetime, int, int, str, TimeInterval]] = []
    for interviewer in interviewers:
        slots = find_available_slots(
            weekly_windows=interviewer.weekly_windows,
            busy_intervals=interviewer.busy_intervals,
            window_start=window_start,
            window_end=window_end,
            duration_minutes=duration_minutes,
            step_minutes=step_minutes,
            max_slots=max_suggestions,
        )
        for slot in slots:
            heapq.heappush(
                heap,
                (
                    slot.start,
                    interviewer.active_interview_count,
                    interviewer.interviewer_id,
                    interviewer.interviewer_name,
                    slot,
                ),
            )

    suggestions: list[SuggestedSlot] = []
    while heap and len(suggestions) < max_suggestions:
        _, _, interviewer_id, interviewer_name, slot = heapq.heappop(heap)
        suggestions.append(
            SuggestedSlot(
                interviewer_id=interviewer_id,
                interviewer_name=interviewer_name,
                start=slot.start,
                end=slot.end,
            )
        )
    return suggestions
