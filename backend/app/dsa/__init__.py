"""Data Structures & Algorithms modules for TalentFlow."""

from app.dsa.onboarding_dag import TaskNode, resolve_task_statuses, topological_sort_tasks
from app.dsa.ranking import CandidateProfile, RankedCandidate, SkillTrie, compute_match_score, rank_candidates_top_k
from app.dsa.scheduler import (
    InterviewerSchedule,
    SuggestedSlot,
    TimeInterval,
    WeeklyWindow,
    auto_assign_slot,
    find_available_slots,
    has_conflict,
    merge_busy_intervals,
)

__all__ = [
    "CandidateProfile",
    "InterviewerSchedule",
    "RankedCandidate",
    "SkillTrie",
    "SuggestedSlot",
    "TaskNode",
    "TimeInterval",
    "WeeklyWindow",
    "auto_assign_slot",
    "compute_match_score",
    "find_available_slots",
    "has_conflict",
    "merge_busy_intervals",
    "rank_candidates_top_k",
    "resolve_task_statuses",
    "topological_sort_tasks",
]
