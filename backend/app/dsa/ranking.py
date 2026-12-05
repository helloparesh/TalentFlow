"""DSA implementations for ATS skill autocomplete and top-K candidate ranking."""

from __future__ import annotations

import heapq
from dataclasses import dataclass
from typing import Iterable, Sequence


class _TrieNode:
    __slots__ = ("children", "terminal_value")

    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.terminal_value: str | None = None


class SkillTrie:
    """Prefix Trie for O(L) skill normalization and autocomplete suggestions."""

    def __init__(self, initial_skills: Iterable[str] = ()) -> None:
        self._root = _TrieNode()
        for skill in initial_skills:
            self.insert(skill)

    def insert(self, skill: str) -> None:
        cleaned = skill.strip()
        if not cleaned:
            return
        node = self._root
        for ch in cleaned.lower():
            if ch not in node.children:
                node.children[ch] = _TrieNode()
            node = node.children[ch]
        if node.terminal_value is None:
            node.terminal_value = cleaned

    def search_prefix(self, prefix: str, limit: int = 10) -> list[str]:
        """Return up to `limit` skills matching `prefix` in lexicographical DFS order."""
        node = self._root
        for ch in prefix.strip().lower():
            if ch not in node.children:
                return []
            node = node.children[ch]

        results: list[str] = []

        def dfs(curr: _TrieNode) -> None:
            if len(results) >= limit:
                return
            if curr.terminal_value is not None:
                results.append(curr.terminal_value)
            for key in sorted(curr.children.keys()):
                if len(results) >= limit:
                    break
                dfs(curr.children[key])

        dfs(node)
        return results


@dataclass(frozen=True)
class CandidateProfile:
    candidate_id: int
    full_name: str
    skills: Sequence[str]
    years_experience: float
    has_resume: bool = False
    has_portfolio: bool = False


@dataclass(frozen=True)
class RankedCandidate:
    candidate_id: int
    full_name: str
    score: float
    matched_skills: list[str]
    missing_skills: list[str]


def compute_match_score(
    required_skills: Sequence[str],
    exp_min: float,
    exp_max: float,
    candidate_skills: Sequence[str],
    years_experience: float,
    has_resume: bool = False,
    has_portfolio: bool = False,
) -> tuple[float, list[str], list[str]]:
    """Compute a deterministic 0-100 ATS match score using normalized set intersection."""
    req_map = {s.strip().lower(): s.strip() for s in required_skills if s.strip()}
    cand_map = {s.strip().lower(): s.strip() for s in candidate_skills if s.strip()}

    if not req_map:
        skill_score = 65.0
        matched = list(cand_map.values())
        missing: list[str] = []
    else:
        matched_keys = [k for k in req_map if k in cand_map]
        missing_keys = [k for k in req_map if k not in cand_map]
        matched = [req_map[k] for k in matched_keys]
        missing = [req_map[k] for k in missing_keys]
        skill_score = (len(matched_keys) / len(req_map)) * 65.0

    # Experience fit (up to 25 points)
    if exp_min <= years_experience <= max(exp_max, exp_min):
        exp_score = 25.0
    elif years_experience < exp_min:
        gap = exp_min - years_experience
        exp_score = max(0.0, 25.0 - gap * 7.5)
    else:
        # Overqualified has gentle decay
        gap = years_experience - exp_max
        exp_score = max(12.0, 25.0 - gap * 2.0)

    # Profile completeness bonus (up to 10 points)
    profile_score = (5.0 if has_resume else 0.0) + (5.0 if has_portfolio else 0.0)

    total = round(min(100.0, skill_score + exp_score + profile_score), 2)
    return total, matched, missing


def rank_candidates_top_k(
    required_skills: Sequence[str],
    exp_min: float,
    exp_max: float,
    candidates: Iterable[CandidateProfile],
    top_k: int | None = None,
) -> list[RankedCandidate]:
    """Rank candidates using a min-heap in O(N log K) time."""
    min_heap: list[tuple[float, int, RankedCandidate]] = []
    for cand in candidates:
        score, matched, missing = compute_match_score(
            required_skills=required_skills,
            exp_min=exp_min,
            exp_max=exp_max,
            candidate_skills=cand.skills,
            years_experience=cand.years_experience,
            has_resume=cand.has_resume,
            has_portfolio=cand.has_portfolio,
        )
        ranked = RankedCandidate(
            candidate_id=cand.candidate_id,
            full_name=cand.full_name,
            score=score,
            matched_skills=matched,
            missing_skills=missing,
        )
        # Negate candidate_id for deterministic tie-breaking (earlier ID wins on tie)
        item = (score, -cand.candidate_id, ranked)
        if top_k is None or top_k <= 0:
            heapq.heappush(min_heap, item)
        elif len(min_heap) < top_k:
            heapq.heappush(min_heap, item)
        elif item > min_heap[0]:
            heapq.heapreplace(min_heap, item)

    ordered = sorted(min_heap, key=lambda x: (x[0], x[1]), reverse=True)
    return [entry[2] for entry in ordered]
