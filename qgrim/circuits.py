"""CHSH test and built-in circuits (Sections 7-8).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
import math
import random
from typing import Dict, Tuple
from .assembler import assemble
from .isa import STATES
from .simulator import QGRIMSim
from .validate import _validate_nonnegative_integer


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 7: CHSH BELL INEQUALITY TEST
# ═══════════════════════════════════════════════════════════════════════════════

def _ry_gate(sim: "QGRIMSim", q: int, theta: float):
    """
    Apply Ry(theta) to qubit q of sim (float-exact, not quantized).
    Used internally for CHSH basis rotations — not part of the ISA.
    Ry(θ) = [[cos(θ/2), -sin(θ/2)],
              [sin(θ/2),  cos(θ/2)]]
    """
    c = math.cos(theta / 2)
    s = math.sin(theta / 2)
    mask = 1 << q
    new = sim.state[:]
    for i in range(STATES):
        if i & mask:
            continue
        j = i | mask
        a0, a1 = sim.state[i], sim.state[j]
        new[i] =  c * a0 - s * a1
        new[j] =  s * a0 + c * a1
    sim.state = new


def chsh_test(shots_per_setting: int = 500) -> str:
    """
    CHSH Bell inequality test using the Bell state |Φ+⟩.

    Measures E(a,b) = P(same) - P(diff) with Ry basis rotations.
    Settings for maximum violation with |Φ+⟩:
      a=0,    a'=π/2
      b=π/4,  b'=3π/4
    Theory: E(a,b) = cos(a - b)  →  S = 2√2 ≈ 2.828

    Classical bound:  |S| ≤ 2
    Quantum maximum:  |S| = 2√2 ≈ 2.828
    """
    shots_per_setting = _validate_nonnegative_integer(shots_per_setting, "shots_per_setting", 1)
    settings = [
        ("a=0,    b=π/4",   0.0,             math.pi / 4),
        ("a=0,    b=3π/4",  0.0,             3 * math.pi / 4),
        ("a=π/2,  b=π/4",   math.pi / 2,     math.pi / 4),
        ("a=π/2,  b=3π/4",  math.pi / 2,     3 * math.pi / 4),
    ]
    # Theoretical E values
    theory = [math.cos(a - b) for (_, a, b) in settings]
    theory_S = theory[0] - theory[1] + theory[2] + theory[3]

    correlations = []
    rng = random.Random(0xBEEF)
    bell_prog = assemble("INIT\nH 0\nCNOT 0 1\nHALT")

    lines = ["\n═══ CHSH Bell Inequality Test ═══",
             f"Shots per setting: {shots_per_setting}",
             f"Theoretical maximum S = {theory_S:.4f}",
             "─" * 56]

    for label, a_ang, b_ang in settings:
        same = diff = 0
        for _ in range(shots_per_setting):
            sim = QGRIMSim(seed=rng.randint(0, 0xFFFFFFFF))
            sim.run(bell_prog)
            # Rotate Alice (q0) and Bob (q1) measurement bases
            _ry_gate(sim, 0, a_ang)
            _ry_gate(sim, 1, b_ang)
            # Now measure in Z-basis
            m0 = sim._measure(0)
            m1 = sim._measure(1)
            if m0 == m1:
                same += 1
            else:
                diff += 1
        E = (same - diff) / shots_per_setting
        th = math.cos(a_ang - b_ang)
        correlations.append(E)
        lines.append(f"  {label:<18}  E = {E:+.4f}  (theory: {th:+.4f})")

    S = correlations[0] - correlations[1] + correlations[2] + correlations[3]
    lines.append("─" * 56)
    lines.append(f"  CHSH value  S = {S:+.4f}  (theory: {theory_S:+.4f})")
    lines.append(f"  Classical bound: |S| ≤ 2.0000")
    lines.append(f"  Quantum maximum: |S| = 2.8284")
    if abs(S) > 2.0:
        excess = abs(S) - 2.0
        lines.append(f"  ✓ BELL INEQUALITY VIOLATED  (by {excess:.4f})")
        lines.append(f"  Quantum behaviour confirmed — no local hidden variables")
    else:
        lines.append(f"  ✗ No violation detected (increase shots or reduce noise)")
    lines.append("═" * 56)
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 8: BUILT-IN CIRCUITS
# ═══════════════════════════════════════════════════════════════════════════════

BUILTIN_CIRCUITS: Dict[str, Tuple[str, str]] = {

    # ── fundamental entanglement ────────────────────────────────────────────
    "bell": (
        "Bell state |Φ+⟩ = (|0000⟩ + |0011⟩)/√2  [with measurement]",
        """\
INIT
H 0
CNOT 0 1
MEASURE 0
MEASURE 1
HALT
"""),

    "bell_nomeas": (
        "Bell superposition without measurement — see amplitudes directly",
        """\
INIT
H 0
CNOT 0 1
HALT
"""),

    "ghz": (
        "3-qubit GHZ state: (|000⟩ + |111⟩)/√2",
        """\
INIT
H 0
CNOT 0 1
CNOT 1 2
MEASURE 0
MEASURE 1
MEASURE 2
HALT
"""),

    "cluster4": (
        "4-qubit cluster / graph state (universal resource for measurement-based QC)",
        """\
INIT
H 0
H 1
H 2
H 3
CZ 0 1
CZ 1 2
CZ 2 3
HALT
"""),

    # ── algorithms ─────────────────────────────────────────────────────────
    "deutsch": (
        "Deutsch algorithm: constant oracle (answer = 0 always) — q0 tells you",
        """\
INIT
; Input qubit q0 in |+⟩, ancilla q1 in |−⟩
H 0
X 1
H 1
; Oracle for constant-0 function: do nothing (f(x)=0 for all x)
; If f were balanced (f(x)=x), we would add CNOT 0 1 here
H 0
MEASURE 0
HALT
; q0=0 means constant function, q0=1 means balanced function
"""),

    "deutsch_balanced": (
        "Deutsch algorithm: balanced oracle (CNOT) — q0 will be |1⟩",
        """\
INIT
H 0
X 1
H 1
; Oracle for balanced function f(x) = x: CNOT
CNOT 0 1
H 0
MEASURE 0
HALT
"""),

    "bv": (
        "Bernstein-Vazirani: find hidden string s=101 in one query",
        """\
INIT
; Hadamard all input qubits (q0,q1,q2) and ancilla q3
H 0
H 1
H 2
X 3
H 3
; Oracle: CNOT q_i → q3 for each bit of s=101 (bits 0 and 2)
CNOT 0 3
; bit 1 of s is 0, skip CNOT 1 3
CNOT 2 3
; Hadamard input qubits
H 0
H 1
H 2
; Measure — result should be s = 101
MEASURE 0
MEASURE 1
MEASURE 2
HALT
"""),

    "grover": (
        "Grover search for |0101⟩ (engineering reconstruction, q0 is LSB)",
        """\
INIT
; Engineering reconstruction: one standard Grover iteration on four qubits.
; Target |0101> is index 5 because q0 is the least-significant bit.
; MARK/REFLECT are simulator-only basis operators, not hardware ISA.
; Oracle O = I - 2|5><5|. X1,X3 map target index 5 to index 15.
H 0
H 1
H 2
H 3
X 1
X 3
MARK 15
X 1
X 3
; Diffusion D = 2|s><s| - I.
; REFLECT 15 is 2|1111><1111| - I, so H X REFLECT X H = D.
H 0
H 1
H 2
H 3
X 0
X 1
X 2
X 3
REFLECT 15
X 0
X 1
X 2
X 3
H 0
H 1
H 2
H 3
HALT
"""),

    "qft": (
        "Quantum Fourier Transform on 3 qubits (forward, q0 is LSB)",
        """\
INIT
; Engineering reconstruction: forward QFT on q0,q1,q2.
; Convention: F|x> = sum_y exp(+2πi*x*y/8)|y>/sqrt(8), q0 is LSB.
; CP(c,t,theta) = P_c(theta/2) P_t(theta/2) CNOT(c,t)
;                 P_t(-theta/2) CNOT(c,t).
; Prepare q2 first because q0 is the least-significant wire.
H 2
; CP(q1,q2,π/2)
PHASE 1 2
PHASE 2 2
CNOT 1 2
PHASE 2 14
CNOT 1 2
; CP(q0,q2,π/4)
PHASE 0 1
PHASE 2 1
CNOT 0 2
PHASE 2 15
CNOT 0 2
H 1
; CP(q0,q1,π/2)
PHASE 0 2
PHASE 1 2
CNOT 0 1
PHASE 1 14
CNOT 0 1
H 0
; Reverse-wire swap for the declared integer-index convention.
SWAP 0 2
HALT
"""),

    "teleport": (
        "Quantum teleportation of |+⟩ from q0 to q2",
        """\
INIT
; Prepare |+⟩ message on q0
H 0
; Create Bell pair on q1,q2
H 1
CNOT 1 2
; Bell measurement on q0,q1
CNOT 0 1
H 0
MEASURE 0
MEASURE 1
; Classical corrections: X if m1=1, Z if m0=1
IFX 1 2
IFZ 0 2
HALT
"""),

    "superdense": (
        "Superdense coding: encode 2 classical bits (11) in 1 qubit",
        """\
INIT
; Alice and Bob share Bell pair
H 0
CNOT 0 1
; Alice wants to send bits '11': apply X then Z to her qubit q0
X 0
PHASE 0 8
; Bob decodes: CNOT then H
CNOT 0 1
H 0
; Bob measures both qubits — should get 1,1
MEASURE 0
MEASURE 1
HALT
"""),

    "phase_kickback": (
        "Phase kickback: control qubit picks up phase from target eigenstate",
        """\
INIT
H 0
X 1
H 1
CNOT 0 1
H 0
MEASURE 0
HALT
"""),

    # ── gates showcase ──────────────────────────────────────────────────────
    "toffoli": (
        "Toffoli (CCX) gate: flip q2 only when q0=1 AND q1=1",
        """\
INIT
X 0
X 1
CCX 0 1 2
MEASURE 0
MEASURE 1
MEASURE 2
HALT
"""),

    "superpos_all": (
        "All 4 qubits in uniform superposition (Hadamard register)",
        """\
INIT
H 0
H 1
H 2
H 3
HALT
"""),

    "t_gate": (
        "T gate (π/4 phase) demo — produces |+i⟩-like output",
        """\
INIT
H 0
T 0
H 0
HALT
"""),

    "qrng": (
        "Quantum random number generator — 4 truly random bits",
        """\
INIT
H 0
H 1
H 2
H 3
MEASURE 0
MEASURE 1
MEASURE 2
MEASURE 3
HALT
"""),

    "y_gate": (
        "Pauli-Y gate demo: Y|0⟩ = i|1⟩",
        """\
INIT
Y 0
MEASURE 0
HALT
"""),

    "cz_demo": (
        "Controlled-Z demo: |++⟩ → Bell-like state via CZ",
        """\
INIT
H 0
H 1
CZ 0 1
H 0
H 1
HALT
"""),

    "qpe": (
        "Quantum Phase Estimation sketch: estimate phase of Z gate (eigenvalue=-1)",
        """\
INIT
; Prepare clock qubit q0 in |+⟩, eigenstate of Z in q1 = |1⟩
H 0
X 1
; Controlled-Z: q0 controls phase on q1
; Z has eigenvalue e^(iπ) = -1, so clock picks up phase π
CZ 0 1
; Inverse QFT on clock (just H for 1-qubit clock)
H 0
MEASURE 0
HALT
; q0=1 means phase = π (Z gate)
"""),
}


def list_circuits() -> str:
    lines = ["\nBuilt-in circuits:"]
    lines.append(f"  {'Name':<20}  Description")
    lines.append(f"  {'─'*20}  {'─'*50}")
    for name, (desc, _) in BUILTIN_CIRCUITS.items():
        lines.append(f"  {name:<20}  {desc}")
    return "\n".join(lines)


