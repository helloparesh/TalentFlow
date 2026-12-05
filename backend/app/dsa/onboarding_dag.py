"""DSA Directed Acyclic Graph (DAG) topological sort for prerequisite onboarding tasks."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence


@dataclass(frozen=True)
class TaskNode:
    task_key: str
    prerequisite_keys: Sequence[str]
    status: str  # LOCKED | PENDING | SUBMITTED | COMPLETED


def topological_sort_tasks(tasks: Iterable[TaskNode]) -> list[str]:
    """Return task keys in valid dependency order via Kahn's algorithm in O(V + E) time."""
    task_list = list(tasks)
    known = {t.task_key for t in task_list}
    in_degree: dict[str, int] = {t.task_key: 0 for t in task_list}
    dependents: dict[str, list[str]] = {t.task_key: [] for t in task_list}

    for task in task_list:
        for prereq in task.prerequisite_keys:
            if prereq not in known:
                raise ValueError(f"Unknown prerequisite '{prereq}' for task '{task.task_key}'")
            dependents[prereq].append(task.task_key)
            in_degree[task.task_key] += 1

    queue = deque(sorted(k for k, deg in in_degree.items() if deg == 0))
    order: list[str] = []

    while queue:
        curr = queue.popleft()
        order.append(curr)
        for nxt in sorted(dependents[curr]):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(order) != len(task_list):
        raise ValueError("Cycle detected in onboarding task dependency graph")
    return order


def resolve_task_statuses(tasks: Sequence[TaskNode]) -> dict[str, str]:
    """Recompute LOCKED vs PENDING states based on whether prerequisites are COMPLETED."""
    # Validates DAG is acyclic
    topo_order = topological_sort_tasks(tasks)
    task_map: Mapping[str, TaskNode] = {t.task_key: t for t in tasks}
    updated: dict[str, str] = {}

    for key in topo_order:
        task = task_map[key]
        if task.status in ("SUBMITTED", "COMPLETED"):
            updated[key] = task.status
            continue

        prereqs_done = all(
            updated.get(pr, task_map[pr].status) == "COMPLETED" for pr in task.prerequisite_keys
        )
        updated[key] = "PENDING" if prereqs_done else "LOCKED"

    return updated
