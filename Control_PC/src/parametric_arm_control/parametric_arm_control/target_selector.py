#!/usr/bin/env python3
import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence

from parametric_arm_interfaces.msg import DetectedObject, DetectedObjectArray


DEFAULT_TARGET_ALIASES: Dict[str, Sequence[str]] = {
    "물컵": ("cup", "bottles", "mug", "glass"),
    "컵": ("cup", "bottles", "mug", "glass"),
    "휴대폰": ("cell_phone", "cell phone", "phone", "mobile phone"),
    "핸드폰": ("cell_phone", "cell phone", "phone", "mobile phone"),
    "리모컨": ("remote_control", "remote", "remote control"),
    "휴지": ("tissue", "toilet paper", "paper towel"),
    "물병": ("bottles", "drinks", "cup"),
    "bottle": ("bottles", "water bottle", "drinks"),
    "bottles": ("bottle", "water bottle", "drinks"),
    "water bottle": ("bottles", "drinks"),
    "orange": ("oranges",),
    "oranges": ("orange",),
}


@dataclass
class SelectionResult:
    selected: DetectedObject | None
    alternatives: List[DetectedObject]
    reason: str
    ambiguous: bool = False


class TargetSelector:
    def __init__(
        self,
        min_score: float = 0.40,
        ambiguity_score_delta: float = 0.05,
        aliases: Dict[str, Sequence[str]] | None = None,
    ):
        self.min_score = float(min_score)
        self.ambiguity_score_delta = float(ambiguity_score_delta)
        self.aliases = dict(DEFAULT_TARGET_ALIASES)
        if aliases:
            self.aliases.update(aliases)

    def select(
        self,
        detections: DetectedObjectArray,
        target_item: str,
        min_score: float | None = None,
    ) -> SelectionResult:
        threshold = self.min_score if min_score is None else float(min_score)
        candidates = [
            detection
            for detection in detections.objects
            if detection.score >= threshold
            and self._matches_target(detection.label, target_item)
        ]
        if not candidates:
            return SelectionResult(
                selected=None,
                alternatives=[],
                reason=f"No detection matched '{target_item}' above score {threshold:.2f}.",
            )

        ranked = sorted(candidates, key=self._ranking_key, reverse=True)
        selected = ranked[0]
        alternatives = ranked[1:]
        ambiguous = (
            len(ranked) > 1
            and abs(float(ranked[0].score) - float(ranked[1].score))
            <= self.ambiguity_score_delta
        )
        reason = (
            f"Selected {selected.label} score={selected.score:.2f}, "
            f"distance={self._distance(selected):.3f}m."
        )
        if ambiguous:
            reason += " Top candidates are close in score; keeping best candidate for now."
        return SelectionResult(
            selected=selected,
            alternatives=alternatives,
            reason=reason,
            ambiguous=ambiguous,
        )

    def labels_for(self, target_item: str) -> List[str]:
        normalized = self._normalize(target_item)
        labels = [normalized] if normalized else []
        labels.extend(self._normalize(alias) for alias in self.aliases.get(normalized, ()))
        return [label for label in labels if label]

    def _matches_target(self, detection_label: str, target_item: str) -> bool:
        if not target_item.strip():
            return True
        detection = self._normalize(detection_label)
        return detection in set(self.labels_for(target_item))

    @staticmethod
    def _ranking_key(detection: DetectedObject):
        distance = TargetSelector._distance(detection)
        # Prefer high confidence; break ties with nearer objects.
        return (float(detection.score), -distance)

    @staticmethod
    def _distance(detection: DetectedObject) -> float:
        position = detection.pose.pose.position
        return math.sqrt(position.x * position.x + position.y * position.y + position.z * position.z)

    @staticmethod
    def _normalize(label: str) -> str:
        return " ".join(label.strip().casefold().split())
