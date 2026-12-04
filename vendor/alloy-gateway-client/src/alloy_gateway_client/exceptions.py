from uuid import UUID

from alloy_gateway_client import models


class GatewayClientError(Exception):
    """Base class for gateway client errors."""


# Authentcaition realted errors
class AuthenticationError(GatewayClientError):
    """Base class for authentication-related errors."""


class MissingAuthenticationError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__("Missing authentication token or scheme.")


class InvalidAuthenticationError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__("Authentication token is invalid or expired.")


# Device related errors
class DeviceInstanceNotFoundError(GatewayClientError):
    def __init__(self, device_slug: str, instance_version: str) -> None:
        self.device_slug = device_slug
        self.instance_version = instance_version
        super().__init__(
            f"Device instance '{device_slug}' with version "
            f"'{instance_version}' was not found."
        )


class DeviceInstanceNotLatestError(GatewayClientError):
    def __init__(
        self,
        device_slug: str,
        requested_version: str,
        latest_version: str,
    ) -> None:
        self.device_slug = device_slug
        self.requested_version = requested_version
        self.latest_version = latest_version

        super().__init__(
            f"Device instance '{device_slug}' version '{requested_version}' "
            f"is not the latest version. Latest version is '{latest_version}'."
        )


# Job related errors
class JobNotFoundError(GatewayClientError):
    def __init__(self, job_id: UUID) -> None:
        self.job_id = str(job_id)
        super().__init__(f"Job '{self.job_id}' was not found.")


class JobResultNotAvailableError(GatewayClientError):
    def __init__(self, job_id: UUID, job_status: models.JobStatus) -> None:
        self.job_id = job_id
        self.job_status = job_status

        super().__init__(
            f"Result for job '{job_id}' is unavailable (status: {job_status.name})."
        )


class JobAlreadyProcessedError(GatewayClientError):
    def __init__(self, job_id: UUID) -> None:
        self.job_id = str(job_id)

        super().__init__(f"Job '{self.job_id}' has already been processed ")
