from __future__ import annotations

from typing import Any

import grpc
from google.protobuf.json_format import ParseDict

from alloy_gateway_client import models
from alloy_gateway_client.async_runner import AsyncRunner
from alloy_gateway_client.channel import rpc_channel
from alloy_gateway_client.error_mapping import translate_grpc_error
from alloy_gateway_client.grpc.generated import job_service_pb2, job_service_pb2_grpc
from alloy_gateway_client.mappers import job_mappers


class AsyncAdapterClient:
    def __init__(self, server_address: str, authentication_token: str) -> None:

        self.channel = rpc_channel.get_grpc_channel(
            server_address=server_address, authentication_token=authentication_token
        )

        self.stub = job_service_pb2_grpc.JobServiceStub(self.channel)

    async def submit_job(
        self,
        shots: int,
        circuit: dict[str, Any],
        generator: str,
        name: str | None = None,
        tag: str | None = None,
    ) -> AsyncJobHandle:

        request = job_service_pb2.JobSubmissionRequest(
            shots=shots,
            generator=generator,
            name=name,
            tag=tag,
        )

        ParseDict(circuit, request.circuit)

        try:
            job = await self.stub.SubmitJob(request)
        except grpc.aio.AioRpcError as exc:
            raise translate_grpc_error(exc)

        return AsyncJobHandle(
            job_id=job.job_id,
            client=self,
        )

    async def close(self) -> None:
        await self.channel.close()


class AsyncJobHandle:
    def __init__(
        self,
        job_id: str,
        client: AsyncAdapterClient,
    ) -> None:
        self.job_id = job_id
        self.client = client

    async def get_status(self) -> models.JobStatus:
        request = job_service_pb2.JobStatusRequest(job_id=self.job_id)

        try:
            response: job_service_pb2.JobStatusResponse = (
                await self.client.stub.GetJobStatus(request)
            )
        except grpc.aio.AioRpcError as exc:
            raise translate_grpc_error(exc)

        return models.JobStatus(response.status)

    async def get_result(self) -> models.JobResult:
        """Retrieve the result of the job.

        Raises:
            JobResultNotAvailableError: If the job result is not yet available.
        """

        request = job_service_pb2.JobResultRequest(job_id=self.job_id)

        try:
            response = await self.client.stub.GetJobResult(request)
        except grpc.aio.AioRpcError as exc:
            raise translate_grpc_error(exc)

        return job_mappers.job_result_from_proto(response)


class JobHandle:
    def __init__(
        self, async_job_handle: AsyncJobHandle, async_runner: AsyncRunner
    ) -> None:
        self.job_id = async_job_handle.job_id
        self._async_job_handle = async_job_handle
        self._async_runner = async_runner

    def get_status(self) -> models.JobStatus:
        return self._async_runner.run(self._async_job_handle.get_status())

    def get_result(self) -> models.JobResult:
        """Retrieve the result of the job.

        Raises:
            JobResultNotAvailableError: If the job result is not yet available.
        """
        return self._async_runner.run(self._async_job_handle.get_result())


class AdapterClient:
    def __init__(self, server_address: str, authentication_token: str) -> None:

        self._async_runner = AsyncRunner()

        async def create_async_client() -> AsyncAdapterClient:
            return AsyncAdapterClient(
                server_address=server_address,
                authentication_token=authentication_token,
            )

        self._async_client: AsyncAdapterClient = self._async_runner.run(
            create_async_client()
        )
        self._closed = False

    def submit_job(
        self,
        shots: int,
        circuit: dict[str, Any],
        generator: str,
        name: str | None = None,
        tag: str | None = None,
    ) -> JobHandle:
        job_handle: AsyncJobHandle = self._async_runner.run(
            self._async_client.submit_job(
                shots=shots, circuit=circuit, generator=generator, name=name, tag=tag
            )
        )

        return JobHandle(async_job_handle=job_handle, async_runner=self._async_runner)

    def close(self) -> None:
        if self._closed:
            return

        try:
            self._async_runner.run(self._async_client.close())
        finally:
            self._async_runner.close()
            self._closed = True
