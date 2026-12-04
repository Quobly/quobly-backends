

from qiskit import QuantumCircuit

from alloy_qiskit_backend.openqasm3 import (
    build_qiskit_circuit_from_openqasm3,
    serialize_qiskit_circuit_to_openqasm3,
)


def to_openqasm(circuit: QuantumCircuit) -> str:
    """Serialize a single circuit to OpenQASM3.

    Uses the Quobly custom serializer, which emits the native
    ``Initialize`` / ``MeasureZZ`` instructions as implicit defcals.
    """
    return serialize_qiskit_circuit_to_openqasm3(circuit)


def from_openqasm(openqasm3_program: str) -> QuantumCircuit:
    """Build a Qiskit circuit from an OpenQASM3 program."""
    return build_qiskit_circuit_from_openqasm3(openqasm3_program)


def convert_circuits(circuits: list[QuantumCircuit]) -> list[str]:
    return [serialize_qiskit_circuit_to_openqasm3(circuit) for circuit in circuits]
