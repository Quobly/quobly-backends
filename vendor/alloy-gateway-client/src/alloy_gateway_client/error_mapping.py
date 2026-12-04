from collections.abc import Callable
from uuid import UUID

import grpc

from alloy_gateway_client import models
from alloy_gateway_client.exceptions import (
    DeviceInstanceNotFoundError,
    DeviceInstanceNotLatestError,
    GatewayClientError,
    InvalidAuthenticationError,
    JobAlreadyProcessedError,
    JobNotFoundError,
    JobResultNotAvailableError,
    MissingAuthenticationError,
)

ErrorFactory = Callable[[dict[str, str]], GatewayClientError]

GRPC_ERROR_TO_GATEWAY_CLIENT_ERROR_MAP: dict[str, ErrorFactory] = {
    # Authentication errors
    "missing_authentication": lambda details: MissingAuthenticationError(),
    "invalid_authentication": lambda details: InvalidAuthenticationError(),
    # Job errors
    "job_not_found": lambda details: JobNotFoundError(job_id=UUID(details["job_id"])),
    "job_result_not_available": lambda details: JobResultNotAvailableError(
        job_id=UUID(details["job_id"]),
        job_status=models.JobStatus[details["job_status"]],
    ),
    "job_already_processed": lambda details: JobAlreadyProcessedError(
        job_id=UUID(details["job_id"])
    ),
    # Device instance errors
    "device_instance_not_found": lambda details: DeviceInstanceNotFoundError(
        device_slug=details["device_slug"],
        instance_version=int(details["instance_version"]),
    ),
    "device_instance_not_latest": lambda details: DeviceInstanceNotLatestError(
        device_slug=details["device_slug"],
        requested_version=int(details["requested_version"]),
        latest_version=int(details["latest_version"]),
    ),
}


def translate_grpc_error(exc: grpc.aio.AioRpcError) -> GatewayClientError:
    metadata = dict(exc.trailing_metadata() or ())

    print("gRPC status:", exc.code())
    print("gRPC metadata:", metadata)

    error_code = metadata.get("error_code")

    print(error_code)

    error_factory = GRPC_ERROR_TO_GATEWAY_CLIENT_ERROR_MAP.get(error_code)

    if error_factory is not None:
        return error_factory(metadata)

    return GatewayClientError(exc.details() or "An unexpected gRPC error occurred.")
