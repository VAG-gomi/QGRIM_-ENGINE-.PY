"""Input validators and fixed-point helpers (head of Section 3; own module to break the simulator/analysis import cycle).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
import math
import numbers
from typing import List
from .isa import ONE_Q12, QUBITS, STATES


def _validate_noise_probability(noise_p: float) -> float:
    """Validate and normalize the public depolarizing probability input."""
    if isinstance(noise_p, bool) or not isinstance(noise_p, numbers.Real):
        raise TypeError("noise_p must be a real number")
    value = float(noise_p)
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError("noise_p must be finite and within [0.0, 1.0]")
    return value


def _validate_nonnegative_integer(value: int, name: str, minimum: int = 0) -> int:
    """Validate an integer count at a public API boundary."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value < minimum:
        comparator = "non-negative" if minimum == 0 else f">= {minimum}"
        raise ValueError(f"{name} must be {comparator}")
    return value


def _validate_qubit_index(q: int) -> int:
    """Validate a public four-qubit index."""
    if isinstance(q, bool) or not isinstance(q, int):
        raise TypeError("qubit index must be an integer")
    if q < 0 or q >= QUBITS:
        raise ValueError(f"qubit index must be in range 0-{QUBITS - 1}")
    return q


def _validate_state_vector(state, name: str) -> List[complex]:
    """Validate a finite state vector without requiring exact unit norm."""
    try:
        values = list(state)
    except TypeError as exc:
        raise TypeError(f"{name} must be a sequence of numeric values") from exc
    if len(values) != STATES:
        raise ValueError(f"{name} must contain exactly {STATES} elements")
    converted = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, numbers.Number):
            raise TypeError(f"{name} must contain only numeric values")
        try:
            z = complex(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise TypeError(f"{name} must contain only numeric values") from exc
        if not math.isfinite(z.real) or not math.isfinite(z.imag):
            raise ValueError(f"{name} must contain only finite numeric values")
        converted.append(z)
    return converted


def _q(x: float) -> float:
    """Round to Q4.12 grid, clamp to representable range (mirrors the RTL)."""
    v = round(x * ONE_Q12)
    v = max(-(1 << 15), min((1 << 15) - 1, v))
    return v / ONE_Q12


def _q_complex(z: complex) -> complex:
    return _q(z.real) + 1j * _q(z.imag)


