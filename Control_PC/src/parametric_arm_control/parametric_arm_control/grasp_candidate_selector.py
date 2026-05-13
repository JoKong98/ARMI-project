#!/usr/bin/env python3
import math
from dataclasses import dataclass
from typing import Sequence

from parametric_arm_interfaces.msg import (
    DetectedObject,
    GraspCandidate,
    GraspCandidateArray,
)

from parametric_arm_control.target_selector import TargetSelector


@dataclass
class GraspSelectionResult:
    selected: GraspCandidate | None
    alternatives: list[GraspCandidate]
    reason: str


class GraspCandidateSelector:
    def __init__(
        self,
        min_quality: float = 0.0,
        max_position_distance: float = 0.18,
        prefer_types: Sequence[str] = ("front", "side", "top_down"),
    ):
        self.min_quality = float(min_quality)
        self.max_position_distance = float(max_position_distance)
        self.prefer_types = tuple(prefer_types)
        self._type_rank = {
            grasp_type: len(self.prefer_types) - index
            for index, grasp_type in enumerate(self.prefer_types)
        }
        self._target_selector = TargetSelector()

    def select(
        self,
        candidates: GraspCandidateArray | None,
        target_item: str,
        selected_detection: DetectedObject | None = None,
        preferred_grasp_mode: str = "",
    ) -> GraspSelectionResult:
        if candidates is None or not candidates.candidates:
            return GraspSelectionResult(None, [], "No grasp candidates are available.")

        filtered = []
        for candidate in candidates.candidates:
            if float(candidate.quality) < self.min_quality:
                continue
            if not self._matches_target(candidate.label, target_item):
                continue
            if (
                selected_detection is not None
                and self._distance(candidate, selected_detection)
                > self.max_position_distance
            ):
                continue
            filtered.append(candidate)

        if not filtered:
            return GraspSelectionResult(
                None,
                [],
                (
                    "No grasp candidate matched the selected target above "
                    f"quality {self.min_quality:.2f}."
                ),
            )

        ranked = sorted(
            filtered,
            key=lambda candidate: self._ranking_key(candidate, preferred_grasp_mode),
            reverse=True,
        )
        selected = ranked[0]
        return GraspSelectionResult(
            selected,
            ranked[1:],
            (
                f"Selected grasp {selected.grasp_type} quality={selected.quality:.2f} "
                f"source={selected.source}."
            ),
        )

    def to_mtc_grasp_mode(self, candidate: GraspCandidate | None, fallback: str) -> str:
        if candidate is None:
            return fallback
        if candidate.grasp_type == "top_down":
            return "top_down"
        if candidate.grasp_type in {"front", "side"}:
            return "front"
        return fallback

    def _matches_target(self, label: str, target_item: str) -> bool:
        if not target_item.strip():
            return True
        return self._target_selector._matches_target(label, target_item)

    def _ranking_key(self, candidate: GraspCandidate, preferred_grasp_mode: str = ""):
        preferred = preferred_grasp_mode.strip().casefold()
        if preferred == "front" and candidate.grasp_type in {"front", "side"}:
            preferred_match = 1
        elif preferred and candidate.grasp_type == preferred:
            preferred_match = 1
        else:
            preferred_match = 0
        return (
            preferred_match,
            self._type_rank.get(candidate.grasp_type, 0),
            float(candidate.quality),
            float(candidate.score),
            1 if candidate.source == "segment_mask" else 0,
        )

    @staticmethod
    def _distance(candidate: GraspCandidate, detection: DetectedObject) -> float:
        grasp = candidate.grasp_pose.pose.position
        target = detection.pose.pose.position
        dx = grasp.x - target.x
        dy = grasp.y - target.y
        dz = grasp.z - target.z
        return math.sqrt(dx * dx + dy * dy + dz * dz)
