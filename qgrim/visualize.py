"""Circuit visualizer and shot sampler (Sections 5-6).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
import random
from typing import Dict, List, Optional, Tuple
from .assembler import assemble
from .isa import QUBITS, WITNESS_LABELS
from .simulator import QGRIMSim
from .validate import _validate_nonnegative_integer


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 5: CIRCUIT VISUALIZER
# ═══════════════════════════════════════════════════════════════════════════════

def draw_circuit(program: List[int], title: str = "") -> str:
    """
    Render an ASCII circuit diagram for the given assembled program.
    Two-qubit gates show vertical connection lines.
    """
    # Build list of column dicts {qubit: symbol}
    cols: List[Dict[int, str]] = []
    for w in program:
        op  = (w >> 12) & 0xF
        a   = (w >>  8) & 0xF
        b   = (w >>  4) & 0xF
        imm =  w        & 0xF
        col: Dict[int, str] = {q: "─" for q in range(QUBITS)}
        two_qubit_pair: Optional[Tuple[int, int]] = None

        if op == 0x0:   # NOP
            for q in range(QUBITS): col[q] = "─"
        elif op == 0x1: col[a] = "H"
        elif op == 0x2: col[a] = "X"
        elif op == 0xA: col[a] = "Y"
        elif op == 0x5 or op == 0xD:
            labels = {0:"I",1:"P1",2:"T",3:"P3",4:"S",5:"P5",
                      6:"P6",7:"P7",8:"Z",9:"P9",10:"PA",11:"PB",
                      12:"S†",13:"PC",14:"T†",15:"PF"}
            col[a] = labels.get(imm, f"P{imm}")
        elif op == 0x3:  # CNOT
            col[a] = "●"
            col[b] = "⊕"
            two_qubit_pair = (a, b)
        elif op == 0xB:  # CZ
            col[a] = "●"
            col[b] = "Z"
            two_qubit_pair = (a, b)
        elif op == 0xC:  # CCX — three qubit; a, b = controls, imm = target
            col[a] = "●"
            col[b] = "●"
            col[imm] = "⊕"
        elif op == 0x7:  # SWAP
            col[a] = "×"
            col[b] = "×"
            two_qubit_pair = (a, b)
        elif op == 0x4: col[a] = "M"
        elif op == 0x6:
            for q in range(QUBITS): col[q] = "0"
        elif op == 0x8: col[a] = f"B{a}"
        elif op == 0x9: col[a] = "T"
        elif op == 0xF:
            for q in range(QUBITS): col[q] = "║"
        elif op == 0xE: col[a] = "W"

        # Fill intermediate qubit rows with │ for two-qubit gates
        if two_qubit_pair is not None:
            lo, hi = sorted(two_qubit_pair)
            for q in range(lo + 1, hi):
                col[q] = "│"
        cols.append(col)

    if not cols:
        return "(empty program)"

    # Render rows
    pad = 3  # symbol cell width
    header = ""
    if title:
        header = f"  Circuit: {title}\n"
    lines = [header + f"  {'─'*(len(cols)*(pad+1)+6)}"]
    for q in range(QUBITS):
        row = f"  q{q} ─"
        for col in cols:
            sym = col.get(q, "─")
            # pad symbol to `pad` characters
            s = sym[:pad].center(pad)
            row += s + "─"
        lines.append(row)
    lines.append(f"  {'─'*(len(cols)*(pad+1)+6)}")
    lines.append(f"  Depth: {len(cols)} steps  |  Qubits: {QUBITS}")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 6: SHOT SAMPLER
# ═══════════════════════════════════════════════════════════════════════════════

def sample_circuit(
    source: str,
    shots: int = 1024,
    seed: int = 0xACE1,
    noise_p: float = 0.0,
) -> Dict[str, int]:
    """
    Run the circuit `shots` times (independent fresh state each run).
    `shots` must be a non-negative integer; zero returns an empty dictionary.
    Returns a dict: 4-bit bitstring → count.
    """
    shots = _validate_nonnegative_integer(shots, "shots")
    program = assemble(source)
    counts: Dict[str, int] = {}
    rng = random.Random(seed)
    for _ in range(shots):
        sim = QGRIMSim(seed=rng.randint(0, 0xFFFFFFFF), noise_p=noise_p)
        sim.run(program)
        bits = "".join(str(sim.measurements.get(q, 0)) for q in range(QUBITS))
        counts[bits] = counts.get(bits, 0) + 1
    return counts


def render_histogram(counts: Dict[str, int], shots: int, width: int = 36) -> str:
    total = sum(counts.values())
    lines = [f"\nHistogram ({shots} shots):", "─" * (width + 30)]
    for key in sorted(counts):
        n = counts[key]
        bar_len = int(n / total * width)
        bar = "█" * bar_len
        pct = n / total * 100
        w = WITNESS_LABELS[int(key, 2)] if len(key) == 4 else "?"
        lines.append(f"  |{key}⟩ [{w}]  {bar:<{width}}  {n:5d}  ({pct:5.1f}%)")
    lines.append("─" * (width + 30))
    return "\n".join(lines)


