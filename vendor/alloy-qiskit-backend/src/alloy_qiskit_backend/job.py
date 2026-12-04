import alloy_gateway_client.models as client_models
from alloy_gateway_client.adapter_client import JobHandle
from qiskit.providers import JobStatus, JobV1

from alloy_qiskit_backend.mappers import status


class AlloyBackendJob(JobV1):

    def __init__(self, backend, job_handle: JobHandle):
        super().__init__(backend, job_handle.job_id)
        self.job_handle = job_handle

    def submit(self) -> None:
        # No need to implement because alloy backend returns
        # submitted jobs
        pass

    def job_id(self) -> str:
        return self._job_id

    def result(self, timeout=None, wait=5, partial=False):
        job_result: client_models.JobResult = self.job_handle.get_result()
        return job_result

    def status(self) -> JobStatus:
        job_status: client_models.JobStatus = self.job_handle.get_status()
        return status.from_client_status_to_qiskit_status (job_status)

    def cancel(self) -> None:
        raise NotImplementedError