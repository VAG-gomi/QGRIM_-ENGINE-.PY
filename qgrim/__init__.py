"""QGRIM v2.1 — Unified Quantum Circuit Engine (package form).

Split from the single file QGRIM_ENGINE.py on 2026-12-13 into one
module per section. QGRIM_ENGINE.py remains as a compatibility
doorway re-exporting this package, so existing imports keep working.
"""

from .isa import QUBITS, STATES, ONE_Q12, PHASE_LUT, WITNESS_LABELS, WITNESS_MEANING, HW_OPCODES, SW_OPCODES, ALL_OPCODES, OPCODE_REV
from .assembler import AsmError, _encode, _validate_qubits, assemble, disassemble, hex_export
from .validate import _validate_noise_probability, _validate_nonnegative_integer, _validate_qubit_index, _validate_state_vector, _q, _q_complex
from .simulator import QGRIMSim
from .analysis import _hermitian_eigenvalues, fidelity
from .visualize import draw_circuit, sample_circuit, render_histogram
from .circuits import _ry_gate, chsh_test, BUILTIN_CIRCUITS, list_circuits
from .cli import save_program, load_program, REPL_HELP, _safe_input, repl, BANNER, _phase_lut_str, menu_run_circuit, menu_shots, menu_custom, menu_noise_sim, menu_chsh, menu_witness, menu_isa, menu_chip_info, menu_bloch, menu_entropy, menu_viz, menu_hex, main_menu, cli

__all__ = ['ALL_OPCODES', 'AsmError', 'BANNER', 'BUILTIN_CIRCUITS', 'HW_OPCODES', 'ONE_Q12', 'OPCODE_REV', 'PHASE_LUT', 'QGRIMSim', 'QUBITS', 'REPL_HELP', 'STATES', 'SW_OPCODES', 'WITNESS_LABELS', 'WITNESS_MEANING', '_encode', '_hermitian_eigenvalues', '_phase_lut_str', '_q', '_q_complex', '_ry_gate', '_safe_input', '_validate_noise_probability', '_validate_nonnegative_integer', '_validate_qubit_index', '_validate_qubits', '_validate_state_vector', 'assemble', 'chsh_test', 'cli', 'disassemble', 'draw_circuit', 'fidelity', 'hex_export', 'list_circuits', 'load_program', 'main_menu', 'menu_bloch', 'menu_chip_info', 'menu_chsh', 'menu_custom', 'menu_entropy', 'menu_hex', 'menu_isa', 'menu_noise_sim', 'menu_run_circuit', 'menu_shots', 'menu_viz', 'menu_witness', 'render_histogram', 'repl', 'sample_circuit', 'save_program']
