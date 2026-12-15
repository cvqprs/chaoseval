"""JSONL Recorder for deterministic, Zero-PII trace logging."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import TextIO

from chaoseval.models import TraceEvent
from chaoseval.recorder.sanitizer import Sanitizer


class Recorder:
    """Appends sanitized TraceEvent records to a local JSONL file.

    Never writes to stdout to preserve MCP stdio JSON-RPC 2.0 stream hygiene.
    """

    def __init__(
        self,
        trace_path: Path | str,
        sanitizer: Sanitizer | None = None,
    ) -> None:
        self.trace_path = Path(trace_path)
        self._sanitizer = sanitizer or Sanitizer()
        self._lock = threading.Lock()
        self._file: TextIO | None = None

    def _ensure_open_locked(self) -> TextIO:
        if self._file is None:
            self.trace_path.parent.mkdir(parents=True, exist_ok=True)
            self._file = self.trace_path.open("a", encoding="utf-8")
        return self._file

    def open(self) -> None:
        """Open the target JSONL file for appending, creating parent directories if needed."""
        with self._lock:
            self._ensure_open_locked()

    def close(self) -> None:
        """Flush and close the underlying JSONL file handle."""
        with self._lock:
            if self._file is not None:
                self._file.flush()
                self._file.close()
                self._file = None

    def record(self, event: TraceEvent) -> TraceEvent:
        """Sanitize and persist a single TraceEvent as one JSONL line."""
        sanitized_payload = self._sanitizer.sanitize(event.payload)
        sanitized_event = event.model_copy(update={"payload": sanitized_payload})
        line = sanitized_event.model_dump_json() + "\n"

        with self._lock:
            file = self._ensure_open_locked()
            file.write(line)
            file.flush()

        return sanitized_event

    def __enter__(self) -> Recorder:
        self.open()
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
