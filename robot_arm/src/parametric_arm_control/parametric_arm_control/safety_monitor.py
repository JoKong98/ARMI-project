#!/usr/bin/env python3
import threading
from typing import Iterable, Sequence

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from std_msgs.msg import String
from std_srvs.srv import Trigger


DEFAULT_ABORT_KEYWORDS = [
    "violation",
    "collision",
    "emergency",
    "abort",
    "danger",
    "limit",
]


class SafetyMonitor:
    def __init__(
        self,
        node,
        diagnostics_topic: str,
        safety_status_topics: Sequence[str],
        stop_service: str,
        abort_keywords: Iterable[str] = DEFAULT_ABORT_KEYWORDS,
        auto_stop_on_abort: bool = True,
    ):
        self.node = node
        self.abort_keywords = [keyword.casefold() for keyword in abort_keywords]
        self.auto_stop_on_abort = bool(auto_stop_on_abort)
        self.hardware_error_message = ""
        self.safety_abort_message = ""
        self._lock = threading.Lock()
        self._stop_requested = False

        self.stop_client = node.create_client(Trigger, stop_service)
        self.diagnostics_subscription = node.create_subscription(
            DiagnosticArray,
            diagnostics_topic,
            self._handle_diagnostics,
            10,
        )
        self.status_subscriptions = [
            node.create_subscription(String, topic, self._make_status_callback(topic), 10)
            for topic in safety_status_topics
            if topic
        ]

    def begin_task(self) -> None:
        with self._lock:
            self.safety_abort_message = ""
            self._stop_requested = False

    def hardware_error(self) -> str:
        with self._lock:
            return self.hardware_error_message

    def abort_message(self) -> str:
        with self._lock:
            return self.safety_abort_message

    def abort_requested(self) -> bool:
        return bool(self.abort_message())

    def request_stop(self) -> None:
        with self._lock:
            if self._stop_requested:
                return
            self._stop_requested = True

        if self.stop_client.service_is_ready():
            self.stop_client.call_async(Trigger.Request())

    def _handle_diagnostics(self, diagnostics: DiagnosticArray) -> None:
        errors = [
            status.message or status.name
            for status in diagnostics.status
            if status.level >= DiagnosticStatus.ERROR
        ]
        with self._lock:
            self.hardware_error_message = "; ".join(errors[:3])

    def _make_status_callback(self, topic: str):
        def callback(message: String) -> None:
            self._handle_safety_status(topic, message.data)

        return callback

    def _handle_safety_status(self, topic: str, text: str) -> None:
        normalized = text.casefold()
        if "recovered" in normalized or normalized.startswith("clear"):
            with self._lock:
                self.safety_abort_message = ""
                self._stop_requested = False
            return

        if not any(keyword in normalized for keyword in self.abort_keywords):
            return

        with self._lock:
            self.safety_abort_message = f"{topic}: {text}"

        self.node.get_logger().error(f"Safety abort requested: {topic}: {text}")
        if self.auto_stop_on_abort:
            self.request_stop()

