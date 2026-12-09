import asyncio
from typing import Any
from uuid import UUID

import grpc

from alloy_gateway_client import models
from alloy_gateway_client.async_runner import AsyncRunner
from alloy_gateway_client.channel import rpc_channel
from alloy_gateway_client.error_mapping import translate_grpc_error
from alloy_gateway_client.grpc.generated import (
    device_service_pb2,
    device_service_pb2_grpc,
    job_service_pb2,
    job_service_pb2_grpc,
)
from alloy_gateway_client.mappers import job_mappers


class AsyncQCClient:
    def __init__(
        self,
        server_address: str,
        device_slug: str,
        device_instance_version: int,
        authentication_token: str,
    ) -> None:

        self.channel = rpc_channel.get_grpc_channel(
            server_address=server_address, authentication_token=authentication_token
        )

        self.stub = job_service_pb2_grpc.JobServiceStub(self.channel)
        self.device_handler_stub = device_service_pb2_grpc.DeviceServiceStub(
            self.channel
        )

        self.device_slug = device_slug
        self.device_instance_version = device_instance_version

        self._initialization_lock = asyncio.Lock()
        self.device_id: str | None = None
        self.device_instance_id: str | None = None

    def _ensure_initialized(self) -> None:
        if self.device_id is None or self.device_instance_id is None:
            raise RuntimeError("QCClient has not been initialized.")

    async def _resolve_device_instance(self):

        response: device_service_pb2.DeviceInstanceResolutionResponse = (
            await self.device_handler_stub.ResolveDeviceInstance(
                device_service_pb2.DeviceInstanceResolutionRequest(
                    device_slug=self.device_slug,
                    device_instance_version=self.device_instance_version,
                )
            )
        )

        self.device_id = response.device_id
        self.device_instance_id = response.device_instance_id

    async def initialize(self) -> None:
        """Initialize the client by resolving its device instance.

        Raises:
            AuthenticationError: If the authentication token is invalid.
            DeviceInstanceNotFoundError: If the requested device instance does not exist.
            DeviceInstanceNotLatestError: If the requested device instance is not the latest version.
        """  # noqa: E501
        async with self._initialization_lock:
            if self.device_id is not None and self.device_instance_id is not None:
                return

            try:
                await self._resolve_device_instance()
            except grpc.aio.AioRpcError as exc:
                raise translate_grpc_error(exc)

    async def get_job(self, non_blocking: bool = False) -> models.Job:

        self._ensure_initialized()

        try:
            job_response: job_service_pb2.GetJobResponse = await self.stub.GetJob(
                job_service_pb2.GetJobRequest(
                    device_id=self.device_id, non_blocking=non_blocking
                )
            )
        except grpc.aio.AioRpcError as exc:
            raise translate_grpc_error(exc)

        if not job_response.HasField("job"):
            return None

        return job_mappers.from_proto(proto=job_response.job)

    async def submit_job_result(
        self,
        job_id: UUID,
        execution_metrics: models.ExecutionMetrics,
        result: dict[str, Any],
    ) -> None:

        self._ensure_initialized()

        request = job_mappers.job_result_submission_request(
            job_id=str(job_id),
            execution_metrics=execution_metrics,
            result=result,
            device_instance_id=self.device_instance_id,
        )

        try:
            await self.stub.SubmitJobResult(request)
        except grpc.aio.AioRpcError as exc:
            raise translate_grpc_error(exc)

    async def submit_job_error(
        self,
        job_id: UUID,
        execution_metrics: models.ExecutionMetrics,
        errors: list[models.JobError],
    ) -> None:

        self._ensure_initialized()

        request = job_mappers.job_error_submission_request(
            job_id=str(job_id),
            execution_metrics=execution_metrics,
            errors=errors,
            device_instance_id=self.device_instance_id,
        )

        try:
            await self.stub.SubmitJobResult(request)
        except grpc.aio.AioRpcError as exc:
            raise translate_grpc_error(exc)

    async def close(self) -> None:
        await self.channel.close()


class QCClient:
    def __init__(
        self,
        server_address: str,
        device_slug: str,
        device_instance_version: int,
        authentication_token: str,
    ) -> None:
        self._async_runner = AsyncRunner()

        async def create_async_client() -> AsyncQCClient:
            return AsyncQCClient(
                server_address=server_address,
                device_slug=device_slug,
                device_instance_version=device_instance_version,
                authentication_token=authentication_token,
            )

        self._async_client: AsyncQCClient = self._async_runner.run(
            create_async_client()
        )
        self._closed = False

    def initialize(self) -> None:
        """Initialize the client by resolving its device instance.

        Raises:
            AuthenticationError: If the authentication token is invalid.
            DeviceInstanceNotFoundError: If the requested device instance does not exist.
            DeviceInstanceNotLatestError: If the requested device instance is not the latest version.
        """  # noqa: E501
        self._async_runner.run(self._async_client.initialize())

    def get_job(self, non_blocking: bool = False) -> models.Job:
        """Retrieve a pending job.

        Args:
            non_blocking: If True, return immediately if no job is available.
            Otherwise, wait until a job becomes available.
        """
        return self._async_runner.run(
            self._async_client.get_job(non_blocking=non_blocking)
        )

    def submit_job_result(
        self,
        job_id: UUID,
        execution_metrics: models.ExecutionMetrics,
        result: dict[str, Any],
    ) -> None:
        self._async_runner.run(
            self._async_client.submit_job_result(
                job_id=job_id, execution_metrics=execution_metrics, result=result
            )
        )

    def submit_job_error(
        self,
        job_id: UUID,
        execution_metrics: models.ExecutionMetrics,
        errors: list[models.JobError],
    ) -> None:
        self._async_runner.run(
            self._async_client.submit_job_error(
                job_id=job_id, execution_metrics=execution_metrics, errors=errors
            )
        )

    @property
    def device_id(self) -> UUID | None:
        """Return the resolved device ID."""
        return self._async_client.device_id

    @property
    def device_instance_id(self) -> UUID | None:
        """Return the resolved device instance ID."""
        return self._async_client.device_instance_id

    def close(self) -> None:
        if self._closed:
            return

        try:
            self._async_runner.run(self._async_client.close())
        finally:
            self._async_runner.close()
            self._closed = True
