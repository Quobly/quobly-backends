from alloy_gateway_client.adapter_client import AdapterClient, JobHandle
from qiskit import QuantumCircuit
from qiskit.providers import BackendV2, Options
from qiskit.transpiler import Target

from alloy_qiskit_backend.config import (
    AdapterClientSettings,
    get_adapter_client_settings,
)
from alloy_qiskit_backend.converters.circuit import convert_circuits
from alloy_qiskit_backend.job import AlloyBackendJob


class AlloyBackend(BackendV2):

    def __init__(self, name: str, num_qubits: int, adapter_client: AdapterClient | None = None,):
        super().__init__(
            name=name,
            backend_version="0.1.0",
        )

        self._num_qubits = num_qubits
        self._target = Target(num_qubits=num_qubits)

        # init adapter client if not provided
        self.adapter_client: AdapterClient = adapter_client or self._create_adapter_client()

    @property
    def target(self) -> Target:
        return self._target

    @property
    def max_circuits(self) -> int | None:
        return 1

    @classmethod
    def _default_options(cls) -> Options:
        return Options(shots=1024)

    def run(self, run_input, **options):

        circuits = (
            [run_input]
            if isinstance(run_input, QuantumCircuit)
            else run_input
        )

        serialized_circuits = convert_circuits(circuits)
        shots = int(options.get("shots", self.options.shots))


        print(serialized_circuits)

        job_handle: JobHandle = self.adapter_client.submit_job(
                shots=shots,
                generator="alloy-qiskit-backend-v1",
                circuit={
                    "circuit_format": "OPENQASM3",
                    "circuits": serialized_circuits,
                },
            )

        return AlloyBackendJob(
            backend=self,
            job_handle=job_handle,
        )


    @staticmethod
    def _create_adapter_client() -> AdapterClient:
        settings: AdapterClientSettings = get_adapter_client_settings()

        return AdapterClient(
            server_address=settings.server_address,
            authentication_token=settings.scoped_token.get_secret_value(),
        )
