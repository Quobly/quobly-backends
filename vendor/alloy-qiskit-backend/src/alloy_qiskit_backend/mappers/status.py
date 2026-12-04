import alloy_gateway_client.models as client_models
from qiskit.providers import JobStatus as QiskitJobStatus

JOB_STATUS_MAPPING = {
    client_models.JobStatus.PENDING: QiskitJobStatus.QUEUED,
    client_models.JobStatus.RUNNING: QiskitJobStatus.RUNNING,
    client_models.JobStatus.COMPLETED: QiskitJobStatus.DONE,
    client_models.JobStatus.FAILED: QiskitJobStatus.ERROR,
    client_models.JobStatus.CANCELLED: QiskitJobStatus.CANCELLED,
}

def from_client_status_to_qiskit_status(status: client_models.JobStatus ) -> QiskitJobStatus:
    return JOB_STATUS_MAPPING[status]