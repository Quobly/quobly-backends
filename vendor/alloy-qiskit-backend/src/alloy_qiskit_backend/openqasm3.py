# --------------------------------------------------------------------------------------
# Copyright (c) 2026 by Quobly
# --------------------------------------------------------------------------------------

import math
import operator
from collections.abc import Callable, Sequence
from typing import ClassVar, Final

import openqasm3
import qiskit.qasm3
from openqasm3.ast import (
    AngleType,
    BinaryExpression,
    BitstringLiteral,
    BitType,
    BooleanLiteral,
    BoolType,
    Cast,
    ClassicalDeclaration,
    ConstantDeclaration,
    DelayInstruction,
    DiscreteSet,
    DurationLiteral,
    Expression,
    FloatLiteral,
    FloatType,
    FunctionCall,
    Identifier,
    ImaginaryLiteral,
    Include,
    IndexedIdentifier,
    IntegerLiteral,
    IntType,
    Program,
    QuantumBarrier,
    QuantumCallExpression,
    QuantumGate,
    QuantumGateDefinition,
    QuantumMeasurementStatement,
    QuantumNop,
    QubitDeclaration,
    RangeDefinition,
    UintType,
    UnaryExpression,
)
from openqasm3.visitor import QASMVisitor
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.circuit import Gate, Parameter
from qiskit.circuit.classical import types
from qiskit.circuit.quantumcircuit import StandardGate
from spin_spam.pioneer import InitializeV1, MeasureZZV1

INITIALIZATION_NAME: Final[str] = InitializeV1((0, 1)).name
MEASUREMENT_NAME: Final[str] = MeasureZZV1().name


class QuantumCircuitBuilder:
    """Incrementally build a Qiskit circuit from QASM3 statements.

    Registers are tracked by name so that multiple, arbitrarily named quantum
    and classical registers are supported and preserved across the round trip.
    """

    _GATE_METHOD_MAP: ClassVar[dict[str, str]] = {"U": "u"}
    """Mapping from QASM gate names to the Qiskit method implementing them."""

    _STANDARD_GATES: ClassVar[dict[str, StandardGate]] = {
        gate.name: gate for gate in StandardGate.all_gates()
    }
    """Lookup of Qiskit standard gates by their (lowercase) circuit method name."""

    def __init__(self) -> None:
        self._qc: QuantumCircuit | None = None
        self._qregs: dict[str, int] = {}
        self._cregs: dict[str, int] = {}
        self._constants: dict[str, float | int | bool] = {}
        self._gate_definitions: dict[str, Gate] = {}

    def get_circuit(self) -> QuantumCircuit:
        assert self._qc is not None
        return self._qc

    def _ensure_circuit(self) -> QuantumCircuit:
        if self._qc is None:
            self._qc = QuantumCircuit()
            # Qiskit's exporter always prints classical registers before quantum
            # ones regardless of creation order, so build them in that canonical
            # order to keep the round trip identical.
            for name, size in self._cregs.items():
                self._qc.add_register(ClassicalRegister(size, name))
            for name, size in self._qregs.items():
                self._qc.add_register(QuantumRegister(size, name))
        return self._qc

    def add_classical_register(self, name: str, size: int) -> None:
        if name in self._cregs:
            raise RuntimeError(f"Duplicate classical register definition: '{name}'.")
        self._cregs[name] = size
        if self._qc is not None:
            self._qc.add_register(ClassicalRegister(size, name))

    def add_quantum_register(self, name: str, size: int) -> None:
        if name in self._qregs:
            raise RuntimeError(f"Duplicate quantum register definition: '{name}'.")
        self._qregs[name] = size
        if self._qc is not None:
            self._qc.add_register(QuantumRegister(size, name))

    def add_constant(self, name: str, value: float | bool) -> None:
        self._constants[name] = value

    def get_constant(self, name: str) -> float | int | bool | None:
        return self._constants.get(name)

    def quantum_register_sizes(self) -> dict[str, int]:
        return dict(self._qregs)

    def classical_register_sizes(self) -> dict[str, int]:
        return dict(self._cregs)

    def quantum_register_offset(self, name: str) -> int:
        offset = 0
        for reg, size in self._qregs.items():
            if reg == name:
                return offset
            offset += size
        raise KeyError(name)

    def classical_register_offset(self, name: str) -> int:
        offset = 0
        for reg, size in self._cregs.items():
            if reg == name:
                return offset
            offset += size
        raise KeyError(name)

    def register_gate_definition(self, name: str, gate: Gate) -> None:
        self._gate_definitions[name] = gate

    def get_gate_definition(self, name: str) -> Gate | None:
        return self._gate_definitions.get(name)

    def add_gate(
        self,
        gate_name: str,
        params,
        qubits: Sequence[int],
    ) -> None:
        qc = self._ensure_circuit()
        if gate_name == INITIALIZATION_NAME:
            qc.append(InitializeV1(params), list(qubits))
            return
        definition = self._gate_definitions.get(gate_name)
        if definition is not None:
            # Bind the call-time values into the definition so the resulting
            # gate is fully numeric and can be transpiled/executed. Qiskit
            # binds a gate by pairing its own parameters with those of its
            # definition; attaching a still-symbolic definition to a gate that
            # carries numeric parameters leaves the definition unbound and
            # blows up during transpilation ("Parameter expression with
            # unbound parameters ... is not numeric"). The parsed gate
            # declaration is kept in the circuit (as a named Gate with the
            # bound definition) so re-serialization can still reproduce it.
            bound_definition = definition.definition.copy()
            if definition.params:
                bound_definition = bound_definition.assign_parameters(
                    dict(zip(definition.params, params))
                )
            gate = Gate(gate_name, definition.num_qubits, params)
            gate.definition = bound_definition
            qc.append(gate, list(qubits))
            return
        method = self._GATE_METHOD_MAP.get(gate_name, gate_name)
        standard = self._STANDARD_GATES.get(method)
        if standard is None:
            if not hasattr(qc, method):
                raise NotImplementedError(f"Unknown or unsupported gate: '{gate_name}'")
            getattr(qc, method)(*params, *qubits)
            return
        gate = standard.gate_class(*params)
        arity = standard.num_qubits
        if arity == 1:
            # A single-qubit gate applied to a whole register/range broadcasts
            # to every qubit.
            for q in qubits:
                qc.append(gate, [q])
            return
        if len(qubits) % arity:
            raise ValueError(
                f"Gate '{gate_name}' expects {arity} qubits, got {len(qubits)}."
            )
        for i in range(0, len(qubits), arity):
            qc.append(gate, qubits[i : i + arity])

    def add_measurement(self, qubits, creg) -> None:
        self._ensure_circuit().append(MeasureZZV1(), qubits, creg)

    def add_delay(self, delay: float, unit: str, qubits) -> None:
        self._ensure_circuit().delay(delay, qubits, unit=unit)

    def add_barrier(self, qubits) -> None:
        self._ensure_circuit().barrier(qubits)


class QASM3toQiskitVisitor(QASMVisitor):
    def generic_visit(self, node, context=None) -> None:
        raise TypeError(f"Unsupported OpenQASM3 construct: {node}")

    def visit_Program(self, node: Program, ctx: QuantumCircuitBuilder) -> None:
        for statement in node.statements:
            self.visit(statement, ctx)

    def visit_Include(self, node: Include, ctx: QuantumCircuitBuilder) -> None:
        # The gates declared by the standard gate library are resolved through
        # the builder's standard-gate lookup, so the include itself has no
        # effect on the circuit. Any other include cannot be resolved.
        if node.filename != "stdgates.inc":
            raise NotImplementedError(f"Unsupported include file: '{node.filename}'")

    def visit_ClassicalDeclaration(
        self, node: ClassicalDeclaration, ctx: QuantumCircuitBuilder
    ):
        if isinstance(node.type, BitType):
            size = (
                self._eval_expr(node.type.size, ctx=ctx)
                if node.type.size is not None
                else 1
            )
            ctx.add_classical_register(node.identifier.name, size)
            return
        # Non-bit classical declarations do not map to circuit bits, but a scalar
        # value initialized here (e.g. an angle) may be referenced by gate
        # parameters, so keep it available as a constant. Non-scalar types
        # (duration, complex) have no supported use in this converter and are
        # ignored rather than reduced to a unit-less number.
        if isinstance(
            node.type, (IntType, UintType, FloatType, BoolType, AngleType)
        ) and isinstance(node.init_expression, Expression):
            ctx.add_constant(
                node.identifier.name, self._eval_expr(node.init_expression, ctx=ctx)
            )

    def visit_ConstantDeclaration(
        self, node: ConstantDeclaration, ctx: QuantumCircuitBuilder
    ):
        ctx.add_constant(
            node.identifier.name, self._eval_expr(node.init_expression, ctx=ctx)
        )

    def visit_QubitDeclaration(
        self, node: QubitDeclaration, ctx: QuantumCircuitBuilder
    ):
        size = self._eval_expr(node.size, ctx=ctx) if node.size is not None else 1
        ctx.add_quantum_register(node.qubit.name, size)

    def visit_QuantumGate(self, node: QuantumGate, ctx: QuantumCircuitBuilder):
        self.raise_if_modified(node)
        ctx.add_gate(
            node.name.name,
            [self._eval_expr(a, ctx=ctx) for a in node.arguments],
            self._extract_qubits(node.qubits, ctx),
        )

    def visit_QuantumGateDefinition(
        self, node: QuantumGateDefinition, ctx: QuantumCircuitBuilder
    ):
        ctx.register_gate_definition(
            node.name.name, self._build_gate_definition(node, ctx)
        )

    def visit_QuantumBarrier(self, node: QuantumBarrier, ctx: QuantumCircuitBuilder):
        ctx.add_barrier(self._extract_qubits(node.qubits, ctx))

    def visit_DelayInstruction(
        self, node: DelayInstruction, ctx: QuantumCircuitBuilder
    ) -> None:
        if not isinstance(node.duration, DurationLiteral):
            raise NotImplementedError(
                f"Only literal delay durations are supported, got: {node.duration}"
            )
        ctx.add_delay(
            node.duration.value,
            node.duration.unit.name,
            self._extract_qubits(node.qubits, ctx),
        )

    def visit_QuantumMeasurementStatement(
        self, node: QuantumMeasurementStatement, ctx: QuantumCircuitBuilder
    ):
        if not isinstance(node.measure, QuantumCallExpression):
            # Only the defcal-based measurement (MEASUREMENT_NAME) is supported;
            # the standard ``measure`` statement has a different AST shape.
            raise TypeError(f"Unsupported OpenQASM3 construct: {node}")
        if node.measure.name.name != MEASUREMENT_NAME:
            raise ValueError(
                f"Unsupported measurement encountered: {node.measure.name.name}"
            )
        ctx.add_measurement(
            self._extract_qubits(node.measure.qubits, ctx),
            self._resolve_classical_target(node.target, ctx),
        )

    # --- Gate definitions

    def _build_gate_definition(
        self, node: QuantumGateDefinition, ctx: QuantumCircuitBuilder
    ) -> Gate:
        qubit_symbols = {q.name: i for i, q in enumerate(node.qubits)}
        param_symbols = {p.name: Parameter(p.name) for p in node.arguments}
        definition = QuantumCircuit(len(node.qubits))
        symbols = {**param_symbols, **qubit_symbols}
        for statement in node.body:
            self._visit_gate_body_statement(statement, definition, ctx, symbols)
        gate = Gate(node.name.name, len(node.qubits), list(param_symbols.values()))
        gate.definition = definition
        return gate

    def _visit_gate_body_statement(
        self, statement, circuit: QuantumCircuit, ctx: QuantumCircuitBuilder, symbols
    ):
        if isinstance(statement, QuantumGate):
            self.raise_if_modified(statement)
            name = statement.name.name
            params = [
                self._eval_expr(a, symbols=symbols, ctx=ctx)
                for a in statement.arguments
            ]
            qubits = self._extract_qubits(statement.qubits, ctx, symbols)
            definition = ctx.get_gate_definition(name)
            if definition is not None:
                # Bind the (possibly symbolic) call-site arguments into the
                # definition so the nested gate is fully resolved, mirroring
                # the behaviour of ``add_gate``.
                bound_definition = definition.definition.copy()
                if definition.params:
                    bound_definition = bound_definition.assign_parameters(
                        dict(zip(definition.params, params))
                    )
                gate = Gate(name, definition.num_qubits, params)
                gate.definition = bound_definition
                circuit.append(gate, qubits)
            else:
                method = ctx._GATE_METHOD_MAP.get(name, name)
                if not hasattr(circuit, method):
                    raise NotImplementedError(
                        f"Unknown or unsupported gate in gate definition: '{name}'"
                    )
                getattr(circuit, method)(*params, *qubits)
        elif isinstance(statement, QuantumBarrier):
            circuit.barrier(self._extract_qubits(statement.qubits, ctx, symbols))
        elif isinstance(statement, QuantumNop):
            return  # nop has no effect on the circuit
        else:
            raise NotImplementedError(
                f"Unsupported statement in gate definition: {statement}"
            )

    @staticmethod
    def raise_if_modified(node: QuantumGate) -> None:
        if node.modifiers:
            raise NotImplementedError(
                f"Gate modifiers are not supported yet: {node.modifiers}"
            )

    _OPERATOR_MAP: ClassVar[dict[str, Callable]] = {
        "+": operator.__add__,
        "-": operator.__sub__,
        "*": operator.__mul__,
        "/": operator.__truediv__,
        "%": operator.__mod__,
        "**": operator.__pow__,
        "==": operator.__eq__,
        "!=": operator.__ne__,
        "<": operator.__lt__,
        "<=": operator.__le__,
        ">": operator.__gt__,
        ">=": operator.__ge__,
        "&&": lambda a, b: int(a and b),
        "||": lambda a, b: int(a or b),
        "&": operator.__and__,
        "|": operator.__or__,
        "^": operator.__xor__,
        "<<": operator.__lshift__,
        ">>": operator.__rshift__,
    }

    _FUNCTION_MAP: ClassVar[dict[str, Callable]] = {
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "asin": math.asin,
        "acos": math.acos,
        "atan": math.atan,
        "atan2": math.atan2,
        "exp": math.exp,
        "ln": math.log,
        "sqrt": math.sqrt,
        "abs": abs,
        "floor": math.floor,
        "ceil": math.ceil,
        "min": min,
        "max": max,
    }

    def _eval_expr(
        self,
        expr: Expression,
        symbols: dict | None = None,
        ctx: QuantumCircuitBuilder | None = None,
    ):
        match expr:
            case IntegerLiteral(value=v) | FloatLiteral(value=v):
                return v
            case BooleanLiteral(value=v):
                return v
            case ImaginaryLiteral(value=v):
                return v * 1j
            case BitstringLiteral(value=v):
                return v
            case Identifier(name="pi"):
                return math.pi
            case Identifier(name=n):
                if symbols is not None and n in symbols:
                    return symbols[n]
                if ctx is not None:
                    value = ctx.get_constant(n)
                    if value is not None:
                        return value
                raise ValueError(f"Unknown identifier: '{n}'")
            case UnaryExpression(op=op, expression=inner):
                value = self._eval_expr(inner, symbols=symbols, ctx=ctx)
                if op.name == "-":
                    return -value
                if op.name == "+":
                    return +value
                if op.name == "!":
                    return not value
                if op.name == "~":
                    return ~value
                raise ValueError(f"Unsupported unary operator: {op.name}")
            case BinaryExpression(op=op, lhs=lhs, rhs=rhs):
                fn = self._OPERATOR_MAP.get(op.name)
                if fn is None:
                    raise ValueError(f"Unsupported binary operator: {op.name}")
                return fn(
                    self._eval_expr(lhs, symbols=symbols, ctx=ctx),
                    self._eval_expr(rhs, symbols=symbols, ctx=ctx),
                )
            case FunctionCall(name=Identifier(name=fn), arguments=args):
                func = self._FUNCTION_MAP.get(fn)
                if func is None:
                    raise ValueError(f"Unsupported function: '{func}'")
                return func(  # type: ignore[operator]
                    *(self._eval_expr(a, symbols=symbols, ctx=ctx) for a in args)
                )
            case Cast(type=t, argument=arg):
                return self._eval_cast(
                    t, self._eval_expr(arg, symbols=symbols, ctx=ctx)
                )
            case _:
                raise ValueError(f"Unsupported expression: {expr}")

    def _eval_cast(self, type, value):
        if isinstance(type, (IntType, UintType)):
            return int(value)
        if isinstance(type, FloatType):
            return float(value)
        if isinstance(type, BoolType):
            return bool(value)
        if isinstance(type, AngleType):
            # Angles are handled as plain numbers.
            return value
        raise ValueError(f"Unsupported cast type: {type}")

    # --- Register / qubit resolution

    def _resolve_classical_target(
        self, target, ctx: QuantumCircuitBuilder
    ) -> list[int]:
        if target is None:
            raise ValueError("Measurement statement is missing a classical target.")
        if isinstance(target, Identifier):
            name = target.name
            offset = ctx.classical_register_offset(name)
            size = ctx.classical_register_sizes()[name]
            return list(range(offset, offset + size))
        if isinstance(target, IndexedIdentifier):
            name = target.name.name
            offset = ctx.classical_register_offset(name)
            size = ctx.classical_register_sizes()[name]
            out: list[int] = []
            for indices in target.indices:
                out.extend(
                    i + offset for i in self._resolve_index(indices, size, None, ctx)
                )
            return out
        raise ValueError(f"Unsupported measurement target: {target}")

    def _extract_qubits(
        self, qubits: list, ctx: QuantumCircuitBuilder, symbols: dict | None = None
    ) -> list[int]:
        out: list[int] = []
        for q in qubits:
            if isinstance(q, IndexedIdentifier):
                name = q.name.name
                offset = ctx.quantum_register_offset(name)
                qsize = ctx.quantum_register_sizes()[name]
                for indices in q.indices:
                    out.extend(
                        i + offset
                        for i in self._resolve_index(indices, qsize, symbols, ctx)
                    )
            elif isinstance(q, Identifier):
                if symbols is not None and q.name in symbols:
                    out.append(symbols[q.name])
                    continue
                size = ctx.quantum_register_sizes().get(q.name)
                if size is None:
                    raise ValueError(f"Unknown quantum register: '{q.name}'")
                offset = ctx.quantum_register_offset(q.name)
                out.extend(range(offset, offset + size))
            else:
                raise TypeError(f"Got non-indexed qubits: {qubits}")
        return out

    def _resolve_index(
        self,
        index,
        register_size: int,
        symbols: dict | None,
        ctx: QuantumCircuitBuilder | None = None,
    ) -> list[int]:
        if isinstance(index, DiscreteSet):
            return [self._eval_expr(e, symbols=symbols, ctx=ctx) for e in index.values]
        if isinstance(index, list):
            out: list[int] = []
            for item in index:
                if isinstance(item, RangeDefinition):
                    start = (
                        self._eval_expr(item.start, symbols=symbols, ctx=ctx)
                        if item.start is not None
                        else 0
                    )
                    if item.end is not None:
                        end = self._eval_expr(item.end, symbols=symbols, ctx=ctx)
                    elif register_size is not None:
                        end = register_size
                    else:
                        raise ValueError(
                            "Open-ended index range requires a known register size."
                        )
                    step = (
                        self._eval_expr(item.step, symbols=symbols, ctx=ctx)
                        if item.step is not None
                        else 1
                    )
                    out.extend(range(start, end, step))
                else:
                    out.append(self._eval_expr(item, symbols=symbols, ctx=ctx))
            return out
        return [self._eval_expr(index, symbols=symbols, ctx=ctx)]


def serialize_qiskit_circuit_to_openqasm3(qc: QuantumCircuit) -> str:
    return qiskit.qasm3.dumps(
        qc,
        implicit_defcals={
            INITIALIZATION_NAME: qiskit.qasm3.DefcalInstruction(
                INITIALIZATION_NAME, 2, 2, None
            ),
            MEASUREMENT_NAME: qiskit.qasm3.DefcalInstruction(
                MEASUREMENT_NAME, 0, 2, types.Bool()
            ),
        },
    )


def build_qiskit_circuit_from_openqasm3(openqasm3_program: str) -> QuantumCircuit:
    """Build a qiskit circuit from an openqasm3 program."""
    builder = QuantumCircuitBuilder()
    QASM3toQiskitVisitor().visit(openqasm3.parse(openqasm3_program), builder)
    return builder.get_circuit()
