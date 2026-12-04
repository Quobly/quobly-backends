from typing import Any
from uuid import UUID

from google.protobuf import struct_pb2
from google.protobuf.json_format import MessageToDict

from alloy_gateway_client import models
from alloy_gateway_client.grpc.generated import job_service_pb2


def from_proto(proto: job_service_pb2.Job) -> models.Job:
    return models.Job(
        id=UUID(proto.id),
        device_id=UUID(proto.device_id),
        shots=proto.shots,
        circuit=MessageToDict(proto.circuit),
        name=proto.name if proto.HasField("name") else None,
        tag=proto.tag if proto.HasField("tag") else None,
        max_duration=(proto.max_duration if proto.HasField("max_duration") else None),
    )


def job_result_from_proto(proto: job_service_pb2.JobResult) -> models.JobResult:
    outcome = proto.WhichOneof("outcome")

    if outcome == "result":
        result = _struct_to_dict(proto.result)
        errors = None
    elif outcome == "errors":
        result = None
        errors = errors = [_map_job_error(error) for error in proto.errors.errors]

    else:
        raise ValueError("JobResult must contain either result or errors")

    return models.JobResult(
        job_id=UUID(proto.job_id),
        result=result,
        errors=errors,
        execution_metrics=(
            _map_execution_metrics(proto.execution_metrics)
            if proto.HasField("execution_metrics")
            else None
        ),
    )


def job_result_submission_request(
    job_id: str,
    execution_metrics: models.ExecutionMetrics,
    result: dict[str, Any],
    device_instance_id: str,
) -> job_service_pb2.SubmitJobResultRequest:

    proto_result = struct_pb2.Struct()
    proto_result.update(result)

    return job_service_pb2.SubmitJobResultRequest(
        job_id=job_id,
        execution_metrics=_map_proto_execution_metrics(execution_metrics),
        result=proto_result,
        device_instance_id=device_instance_id,
    )


def to_proto_job_error(
    error: models.JobError,
) -> job_service_pb2.JobError:

    proto_error = job_service_pb2.JobError(
        code=error.code,
        message=error.message,
    )

    if error.details is not None:
        proto_error.details.update(error.details)

    return proto_error


def job_error_submission_request(
    job_id: str,
    execution_metrics: models.ExecutionMetrics,
    errors: list[models.JobError],
    device_instance_id: str,
) -> job_service_pb2.SubmitJobResultRequest:

    return job_service_pb2.SubmitJobResultRequest(
        job_id=job_id,
        execution_metrics=_map_proto_execution_metrics(execution_metrics),
        errors=job_service_pb2.JobErrors(
            errors=[to_proto_job_error(e) for e in errors]
        ),
        device_instance_id=device_instance_id,
    )


def _struct_to_dict(struct) -> dict[str, Any]:
    return MessageToDict(struct)


def _map_job_error(proto: job_service_pb2.JobError) -> models.JobError:
    return models.JobError(
        code=proto.code,
        message=proto.message,
        details=_struct_to_dict(proto.details) if proto.HasField("details") else None,
    )


def _map_execution_metrics(
    proto: job_service_pb2.ExecutionMetrics,
) -> models.ExecutionMetrics:
    return models.ExecutionMetrics(
        transpilation_time=(
            proto.transpilation_time.ToTimedelta()
            if proto.HasField("transpilation_time")
            else None
        ),
        compilation_time=(
            proto.compilation_time.ToTimedelta()
            if proto.HasField("compilation_time")
            else None
        ),
        qpu_execution_time=(
            proto.qpu_execution_time.ToTimedelta()
            if proto.HasField("qpu_execution_time")
            else None
        ),
        qc_execution_time=(
            proto.qc_execution_time.ToTimedelta()
            if proto.HasField("qc_execution_time")
            else None
        ),
    )


def _map_proto_execution_metrics(
    metrics: models.ExecutionMetrics,
) -> job_service_pb2.ExecutionMetrics:
    return job_service_pb2.ExecutionMetrics(
        transpilation_time=metrics.transpilation_time,
        compilation_time=metrics.compilation_time,
        qpu_execution_time=metrics.qpu_execution_time,
        qc_execution_time=metrics.qc_execution_time,
    )
