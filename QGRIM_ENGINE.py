# ===================================================

# 44% credit goes to replit agent.For writing codes!

# ====================================================
#!/usr/bin/env python3
"""
QGRIM v2.1 — Unified Quantum Circuit Engine  [Reconstructed Engineering Edition]
===============================================================
Self-contained runtime module. Runs on Python 3.8+ including Pydroid (Android); tests and provenance are distributed separately.
No external packages needed — stdlib only.

Features:
  • Full 4-qubit state-vector simulator (Q4.12 fixed-point, matches the FPGA RTL)
  • Depolarizing noise model (configurable per-gate error rate)
  • Assembler: full ISA + macro gates (S, T, Z, SDG, TDG, CX, CY, Y, CZ, Toffoli)
  • Circuit visualizer: ASCII diagram of any assembled program
  • State formula display: amplitudes as ket notation (e.g. 0.707|00⟩ + 0.707|11⟩)
  • Bloch sphere (x,y,z) for any single qubit
  • Entanglement entropy (von Neumann, bipartite Schmidt decomposition)
  • Fidelity between two state vectors
  • CHSH Bell inequality test with correlation measurement
  • Interactive REPL with undo, save, load, formula, bloch commands
  • Shot sampler with ASCII histogram
  • 19 built-in circuits: Bell, GHZ, QFT, teleportation, Deutsch, Bernstein-Vazirani,
    Grover search, superdense coding, quantum RNG, cluster state, QPE sketch, and more
  • Save/load .qasm programs to disk (Pydroid storage compatible)
  • Hex export for FPGA flashing via SPI
  • Full register map and chip info reference
  • Witness / ODEA decoder (S/O/F/X/H labels)

Usage (Pydroid):
  Open this file in Pydroid and tap Run. A numbered menu appears.
  No pip install or internet is required for direct built-in execution; tests and provenance are separate files.

Usage (desktop):
  python3 QGRIM_ENGINE.py                      # interactive menu
  python3 QGRIM_ENGINE.py --run bell           # run built-in circuit
  python3 QGRIM_ENGINE.py --run grover         # run Grover search
  python3 QGRIM_ENGINE.py --shots bell 1024    # histogram
  python3 QGRIM_ENGINE.py --viz bell           # ASCII circuit diagram
  python3 QGRIM_ENGINE.py --chsh               # CHSH Bell test
  python3 QGRIM_ENGINE.py --file mycirc.qasm   # run from file
  python3 QGRIM_ENGINE.py --list               # list all circuits
  python3 QGRIM_ENGINE.py --isa                # instruction set reference
  python3 QGRIM_ENGINE.py --noise 0.02 --run bell  # noisy simulation
"""

from __future__ import annotations
import math

import random
import numbers
import sys
import os
import cmath
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ── Split note (2026-12-13) ─────────────────────────────────────────────────
# The engine now lives in the qgrim package, one module per original
# section (isa, validate, assembler, simulator, analysis, visualize,
# circuits, cli). This file remains as the compatibility doorway:
# every name the single file defined is re-exported here, so existing
# imports (`from QGRIM_ENGINE import QGRIMSim, assemble, ...`) and
# `python3 QGRIM_ENGINE.py --run bell` keep working unchanged.
# On Pydroid, keep this file and the qgrim folder together.

from qgrim import (
    ALL_OPCODES,
    AsmError,
    BANNER,
    BUILTIN_CIRCUITS,
    HW_OPCODES,
    ONE_Q12,
    OPCODE_REV,
    PHASE_LUT,
    QGRIMSim,
    QUBITS,
    REPL_HELP,
    STATES,
    SW_OPCODES,
    WITNESS_LABELS,
    WITNESS_MEANING,
    _encode,
    _hermitian_eigenvalues,
    _phase_lut_str,
    _q,
    _q_complex,
    _ry_gate,
    _safe_input,
    _validate_noise_probability,
    _validate_nonnegative_integer,
    _validate_qubit_index,
    _validate_qubits,
    _validate_state_vector,
    assemble,
    chsh_test,
    cli,
    disassemble,
    draw_circuit,
    fidelity,
    hex_export,
    list_circuits,
    load_program,
    main_menu,
    menu_bloch,
    menu_chip_info,
    menu_chsh,
    menu_custom,
    menu_entropy,
    menu_hex,
    menu_isa,
    menu_noise_sim,
    menu_run_circuit,
    menu_shots,
    menu_viz,
    menu_witness,
    render_histogram,
    repl,
    sample_circuit,
    save_program,
)

if __name__ == "__main__":
    cli()
