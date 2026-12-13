"""Instruction set architecture: constants and look-up tables (Section 1).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
import math
from typing import Dict, List, Tuple


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1: CONSTANTS & LOOK-UP TABLES
# ═══════════════════════════════════════════════════════════════════════════════

QUBITS = 4
STATES = 1 << QUBITS   # 16 basis states
ONE_Q12 = 1 << 12      # 4096

# Phase LUT: 16 angles  k·π/8  for k = 0..15  (matches gate_phase.v exactly)
PHASE_LUT: List[Tuple[float, float]] = [
    (math.cos(k * math.pi / 8), math.sin(k * math.pi / 8)) for k in range(16)
]

# Witness / ODEA label table: maps 4-bit basis index to label
WITNESS_LABELS = ["H","S","S","O","S","F","O","X","S","O","F","X","O","X","X","H"]
WITNESS_MEANING = {
    "H": "Hadamard / identity origin",
    "S": "Superposition state",
    "O": "Observable / collapse point",
    "F": "Field interference node",
    "X": "Entangled / cross-basis",
}

# Hardware ISA opcodes — match FPGA chip exactly
HW_OPCODES: Dict[str, int] = {
    "NOP":     0x0,
    "H":       0x1,
    "X":       0x2,
    "CNOT":    0x3,
    "MEASURE": 0x4,
    "PHASE":   0x5,
    "INIT":    0x6,
    "SWAP":    0x7,
    "LOAD_AMP":0x8,
    "TRACE":   0x9,
    "WAIT":    0xE,
    "HALT":    0xF,
}

# Software-extension opcodes (simulator only — NOT sent to FPGA)
SW_OPCODES: Dict[str, int] = {
    "Y":   0xA,   # Pauli-Y
    "CZ":  0xB,   # Controlled-Z
    "CCX": 0xC,   # Toffoli: A=c1  B=c2  IMM=target
    "RZ":  0xD,   # Alias for PHASE, marks software-only intent
}

# Combined opcode table (used by assembler)
ALL_OPCODES: Dict[str, int] = {**HW_OPCODES, **SW_OPCODES}

# Reverse map for disassembly
OPCODE_REV: Dict[int, str] = {v: k for k, v in HW_OPCODES.items()}
OPCODE_REV.update({0xA: "Y", 0xB: "CZ", 0xC: "CCX", 0xD: "RZ"})

