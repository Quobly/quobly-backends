from dataclasses import dataclass
from datetime import timedelta
from enum import IntEnum
from typing import Any
from uuid import UUID


class JobStatus(IntEnum):
    PENDING = 0
    RUNNING = 1
    COMPLETED = 2
    FAILED = 3
    CANCELLED = 4


@dataclass
class Job:
    id: UUID
    device_id: UUID
    shots: int
    circuit: dict[str, Any]
    name: str | None = None
    tag: str | None = None
    max_duration: int | None = None


@dataclass
class JobError:
    code: str
    message: str
    details: dict[str, Any] | None = None


@dataclass
class ExecutionMetrics:
    transpilation_time: timedelta | None = None
    compilation_time: timedelta | None = None
    qpu_execution_time: timedelta | None = None
    qc_execution_time: timedelta | None = None


@dataclass
class JobResult:
    job_id: UUID
    result: dict[str, Any] | None = None
    errors: list[JobError] | None = None
    execution_metrics: ExecutionMetrics | None = None
