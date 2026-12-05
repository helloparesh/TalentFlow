"""Unit tests for TalentFlow DSA modules (Trie, Min-Heap, Interval Binary Search, DAG Topo-Sort)."""

from datetime import datetime, time
import pytest

from app.dsa.onboarding_dag import TaskNode, resolve_task_statuses, topological_sort_tasks
from app.dsa.ranking import CandidateProfile, SkillTrie, rank_candidates_top_k
from app.dsa.scheduler import (
    InterviewerSchedule,
    TimeInterval,
    WeeklyWindow,
    auto_assign_slot,
    find_available_slots,
    has_conflict,
    merge_busy_intervals,
)


def test_skill_trie_autocomplete() -> None:
    trie = SkillTrie(["Python", "PyTorch", "PyMySQL", "FastAPI", "React.js", "Docker"])
    matches = trie.search_prefix("py")
    assert matches == ["PyMySQL", "Python", "PyTorch"]
    assert trie.search_prefix("nonexistent") == []


def test_min_heap_top_k_ranking() -> None:
    candidates = [
        CandidateProfile(1, "Low Match", ["HTML"], 1.0, False, False),
        CandidateProfile(2, "Perfect Match", ["Python", "FastAPI", "MySQL"], 2.0, True, True),
        CandidateProfile(3, "Medium Match", ["Python", "MySQL"], 2.0, True, False),
    ]
    top2 = rank_candidates_top_k(
        required_skills=["Python", "FastAPI", "MySQL"],
        exp_min=1,
        exp_max=3,
        candidates=candidates,
        top_k=2,
    )
    assert [c.full_name for c in top2] == ["Perfect Match", "Medium Match"]
    assert top2[0].score == 100.0
    assert top2[1].missing_skills == ["FastAPI"]


def test_interval_merge_and_binary_search_conflict() -> None:
    raw = [
        TimeInterval(datetime(2026, 12, 7, 10, 0), datetime(2026, 12, 7, 10, 45)),
        TimeInterval(datetime(2026, 12, 7, 10, 30), datetime(2026, 12, 7, 11, 15)),
        TimeInterval(datetime(2026, 12, 7, 14, 0), datetime(2026, 12, 7, 15, 0)),
    ]
    merged = merge_busy_intervals(raw)
    assert len(merged) == 2
    assert merged[0] == TimeInterval(datetime(2026, 12, 7, 10, 0), datetime(2026, 12, 7, 11, 15))

    # Overlapping
    assert has_conflict(merged, datetime(2026, 12, 7, 10, 45), datetime(2026, 12, 7, 11, 30)) is True
    # Adjacent (touching boundary) must NOT conflict
    assert has_conflict(merged, datetime(2026, 12, 7, 11, 15), datetime(2026, 12, 7, 12, 0)) is False


def test_auto_assign_load_balancing() -> None:
    # Monday Dec 7, 2026
    mon_win = [WeeklyWindow(day_of_week=0, start_time=time(10, 0), end_time=time(12, 0))]
    schedules = [
        InterviewerSchedule(1, "Busy Alice", mon_win, [], active_interview_count=4),
        InterviewerSchedule(2, "Light Bob", mon_win, [], active_interview_count=1),
    ]
    slots = auto_assign_slot(
        interviewers=schedules,
        window_start=datetime(2026, 12, 7, 10, 0),
        window_end=datetime(2026, 12, 7, 12, 0),
        duration_minutes=45,
        step_minutes=30,
        max_suggestions=2,
    )
    assert len(slots) == 2
    assert slots[0].interviewer_name == "Light Bob"
    assert slots[0].start == datetime(2026, 12, 7, 10, 0)


def test_find_available_slots_skips_busy_window() -> None:
    win = [WeeklyWindow(day_of_week=0, start_time=time(10, 0), end_time=time(12, 0))]
    busy = [TimeInterval(datetime(2026, 12, 7, 10, 0), datetime(2026, 12, 7, 11, 0))]
    slots = find_available_slots(
        weekly_windows=win,
        busy_intervals=busy,
        window_start=datetime(2026, 12, 7, 10, 0),
        window_end=datetime(2026, 12, 7, 12, 0),
        duration_minutes=45,
        step_minutes=30,
    )
    assert slots[0] == TimeInterval(datetime(2026, 12, 7, 11, 0), datetime(2026, 12, 7, 11, 45))


def test_onboarding_dag_toposort_and_unlocks() -> None:
    tasks = [
        TaskNode("kyc", [], "COMPLETED"),
        TaskNode("nda", ["kyc"], "PENDING"),
        TaskNode("it", ["kyc", "nda"], "LOCKED"),
    ]
    assert topological_sort_tasks(tasks) == ["kyc", "nda", "it"]
    statuses = resolve_task_statuses(tasks)
    assert statuses == {"kyc": "COMPLETED", "nda": "PENDING", "it": "LOCKED"}

    # Once NDA is completed, IT must unlock from LOCKED -> PENDING
    tasks_after = [
        TaskNode("kyc", [], "COMPLETED"),
        TaskNode("nda", ["kyc"], "COMPLETED"),
        TaskNode("it", ["kyc", "nda"], "LOCKED"),
    ]
    assert resolve_task_statuses(tasks_after)["it"] == "PENDING"


def test_onboarding_dag_rejects_cycles() -> None:
    cyclic = [
        TaskNode("a", ["b"], "PENDING"),
        TaskNode("b", ["a"], "PENDING"),
    ]
    with pytest.raises(ValueError, match="Cycle"):
        topological_sort_tasks(cyclic)
