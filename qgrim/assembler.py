"""Assembler, disassembler and hex export (Section 2).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
from typing import List
from .isa import ALL_OPCODES, OPCODE_REV, QUBITS, STATES


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2: ASSEMBLER  (ISA + macro expansion + software extensions)
# ═══════════════════════════════════════════════════════════════════════════════

class AsmError(Exception):
    pass


def _encode(op: int, a: int = 0, b: int = 0, imm: int = 0) -> int:
    if not (0 <= op <= 0xF and 0 <= a <= 0xF and 0 <= b <= 0xF and 0 <= imm <= 0xF):
        raise AsmError(f"field out of range: op={op} a={a} b={b} imm={imm}")
    return (op << 12) | (a << 8) | (b << 4) | imm


def _validate_qubits(qubits: List[int], lineno: int, mnem: str) -> None:
    """Reject operands outside the simulator's four-qubit domain."""
    for q in qubits:
        if not (0 <= q < QUBITS):
            raise AsmError(
                f"line {lineno}: {mnem} qubit {q} out of range "
                f"(valid 0-{QUBITS - 1})"
            )


def assemble(source: str) -> List[int]:
    """
    Convert QASM text to 16-bit instruction words.
    Handles hardware ISA, software-extension opcodes, and macro aliases.

    Macro aliases (expand to one or more hardware words):
      S  q          — S gate = PHASE q 4     (π/2)
      T  q          — T gate = PHASE q 2     (π/4)
      Z  q          — Z gate = PHASE q 8     (π)
      SDG q         — S† gate = PHASE q 12   (-π/2)
      TDG q         — T† gate = PHASE q 14   (-π/4)
      CX  c t       — alias for CNOT c t
      NOT q         — alias for X q
      TOFFOLI c1 c2 t — alias for CCX c1 c2 t
      CY  c t       — Controlled-Y: SDG t; CNOT c t; S t
      CH  c t       — Controlled-H: approx via S t; H t; T t; CNOT c t; TDG t; H t; SDG t

    Software-extension (sim only, not FPGA):
      Y   q         — Pauli-Y
      CZ  c t       — Controlled-Z
      CCX c1 c2 t   — Toffoli (c1, c2 in A,B; target in IMM)
      RZ  q idx     — RZ rotation (same encoding as PHASE)
            IFX m q        — simulator-only X(q) if measurement m == 1
      IFZ m q        — simulator-only Z(q) if measurement m == 1
      MARK basis     — simulator-only phase flip of one basis state
      REFLECT basis  — simulator-only reflection: +1 on basis, -1 elsewhere

    """
    out: List[int] = []
    for lineno, raw in enumerate(source.splitlines(), 1):
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        parts = line.replace(",", " ").split()
        mnem = parts[0].upper()
        try:
            args = [int(x, 0) for x in parts[1:]]
        except ValueError as e:
            raise AsmError(f"line {lineno}: bad argument — {e}")

        # ── macro aliases ─────────────────────────────────────────
        if mnem == "S":
            if len(args) < 1: raise AsmError(f"line {lineno}: S needs 1 arg")
            _validate_qubits(args[:1], lineno, mnem)
            out.append(_encode(0x5, args[0], 0, 4))
        elif mnem == "T":
            if len(args) < 1: raise AsmError(f"line {lineno}: T needs 1 arg")
            _validate_qubits(args[:1], lineno, mnem)
            out.append(_encode(0x5, args[0], 0, 2))
        elif mnem == "Z":
            if len(args) < 1: raise AsmError(f"line {lineno}: Z needs 1 arg")
            _validate_qubits(args[:1], lineno, mnem)
            out.append(_encode(0x5, args[0], 0, 8))
        elif mnem == "SDG":
            if len(args) < 1: raise AsmError(f"line {lineno}: SDG needs 1 arg")
            _validate_qubits(args[:1], lineno, mnem)
            out.append(_encode(0x5, args[0], 0, 12))
        elif mnem == "TDG":
            if len(args) < 1: raise AsmError(f"line {lineno}: TDG needs 1 arg")
            _validate_qubits(args[:1], lineno, mnem)
            out.append(_encode(0x5, args[0], 0, 14))
        elif mnem in ("CX", "NOT_ALIAS"):
            # CX = CNOT
            if len(args) < 2: raise AsmError(f"line {lineno}: CX needs 2 args")
            _validate_qubits(args[:2], lineno, mnem)
            out.append(_encode(0x3, args[0], args[1]))
        elif mnem == "NOT":
            if len(args) < 1: raise AsmError(f"line {lineno}: NOT needs 1 arg")
            _validate_qubits(args[:1], lineno, mnem)
            out.append(_encode(0x2, args[0]))
        elif mnem == "TOFFOLI":
            if len(args) < 3: raise AsmError(f"line {lineno}: TOFFOLI needs 3 args")
            _validate_qubits(args[:3], lineno, mnem)
            out.append(_encode(0xC, args[0], args[1], args[2]))
        elif mnem == "CY":
            # CY(c, t) = SDG t; CNOT c t; S t
            if len(args) < 2: raise AsmError(f"line {lineno}: CY needs 2 args")
            c, t = args[0], args[1]
            _validate_qubits([c, t], lineno, mnem)
            out.append(_encode(0x5, t, 0, 12))  # SDG target
            out.append(_encode(0x3, c, t))       # CNOT
            out.append(_encode(0x5, t, 0, 4))   # S target
        elif mnem == "CH":
            # CH(c, t) = S t; H t; T t; CNOT c t; TDG t; H t; SDG t
            if len(args) < 2: raise AsmError(f"line {lineno}: CH needs 2 args")
            c, t = args[0], args[1]
            _validate_qubits([c, t], lineno, mnem)
            out.append(_encode(0x5, t, 0, 4))   # S t
            out.append(_encode(0x1, t))          # H t
            out.append(_encode(0x5, t, 0, 2))   # T t
            out.append(_encode(0x3, c, t))       # CNOT c t
            out.append(_encode(0x5, t, 0, 14))  # TDG t
            out.append(_encode(0x1, t))          # H t
            out.append(_encode(0x5, t, 0, 12))  # SDG t
        elif mnem in ("IFX", "IFZ"):
            # Simulator-only measurement-controlled corrections. These use
            # reserved nonzero NOP fields; 0x0000 remains a raw NOP.
            if len(args) < 2:
                raise AsmError(f"line {lineno}: {mnem} needs measurement and target qubits")
            _validate_qubits(args[:2], lineno, mnem)
            cond_code = 1 if mnem == "IFX" else 2
            out.append(_encode(0x0, args[0], args[1], cond_code))
        elif mnem in ("MARK", "REFLECT"):
            # Simulator-only four-qubit basis operators. These use reserved
            # NOP fields and are an engineering extension, not hardware ISA.
            if len(args) < 1:
                raise AsmError(f"line {lineno}: {mnem} needs a basis index")
            if not (0 <= args[0] < STATES):
                raise AsmError(
                    f"line {lineno}: {mnem} basis must be in range 0-{STATES - 1}"
                )
            op_code = 3 if mnem == "MARK" else 4
            out.append(_encode(0x0, args[0], 0, op_code))
        # ── ISA + software-extension opcodes ─────────────────────
        elif mnem in ALL_OPCODES:
            op = ALL_OPCODES[mnem]
            try:
                if mnem in ("NOP", "INIT", "HALT"):
                    out.append(_encode(op))
                elif mnem in ("H", "X", "Y", "MEASURE"):
                    _validate_qubits(args[:1], lineno, mnem)
                    out.append(_encode(op, args[0]))
                elif mnem in ("CNOT", "SWAP", "CZ"):
                    _validate_qubits(args[:2], lineno, mnem)
                    out.append(_encode(op, args[0], args[1]))
                elif mnem in ("PHASE", "RZ"):
                    _validate_qubits(args[:1], lineno, mnem)
                    out.append(_encode(op, args[0], 0, args[1]))
                elif mnem == "CCX":
                    # c1=A, c2=B, target=IMM
                    _validate_qubits(args[:3], lineno, mnem)
                    out.append(_encode(op, args[0], args[1], args[2]))
                elif mnem == "LOAD_AMP":
                    out.append(_encode(op, args[0]))
                elif mnem in ("TRACE", "WAIT"):
                    out.append(_encode(op, 0, 0, args[0] if args else 0))
            except IndexError:
                raise AsmError(f"line {lineno}: not enough operands for {mnem}")
        else:
            raise AsmError(f"line {lineno}: unknown opcode '{mnem}'")
    return out


def disassemble(words: List[int]) -> List[str]:
    """Decode 16-bit words to human-readable assembly lines."""
    rows = []
    for pc, w in enumerate(words):
        op  = (w >> 12) & 0xF
        a   = (w >>  8) & 0xF
        b   = (w >>  4) & 0xF
        imm =  w        & 0xF
        mnem = OPCODE_REV.get(op, f"OP{op:X}")
        if op == 0x0 and imm in (1, 2, 3, 4):
            mnem = {1: "IFX", 2: "IFZ", 3: "MARK", 4: "REFLECT"}[imm]
        # format operands
        if op in (0x0, 0x6, 0xF) and not (op == 0x0 and imm in (1, 2, 3, 4)):  # NOP, INIT, HALT
            ops = ""
        elif op in (0x1, 0x2, 0x4, 0x8, 0xA):  # H X MEASURE LOAD_AMP Y
            ops = f"q{a}"
        elif op in (0x3, 0x7, 0xB):  # CNOT SWAP CZ
            ops = f"q{a}, q{b}"
        elif op == 0x0 and imm in (1, 2):  # IFX/IFZ [SW]
            ops = f"m{a}, q{b}"
        elif op == 0x0 and imm in (3, 4):  # MARK/REFLECT [SW]
            ops = f"|{a:04b}⟩"
        elif op in (0x5, 0xD):  # PHASE RZ
            ops = f"q{a}, {imm}  (φ={imm*22.5:.1f}°)"
        elif op == 0xC:  # CCX
            ops = f"q{a}, q{b}, q{imm}"
        elif op in (0x9, 0xE):  # TRACE WAIT
            ops = f"{imm}"
        else:
            ops = f"a={a} b={b} imm={imm}"
        sw = "  [SW]" if (op in (0xA, 0xB, 0xC, 0xD) or (op == 0x0 and imm in (1, 2, 3, 4))) else ""
        rows.append(f"  {pc:3d}  0x{w:04X}  {mnem:8s} {ops}{sw}")
    return rows


def hex_export(words: List[int]) -> str:
    """Export assembled program as Intel HEX-style dump for FPGA SPI loading."""
    lines = ["; QGRIM v2.1 program — load via SPI at PGM_PAGE/PGM_BASE"]
    lines.append(f"; {len(words)} instruction(s)")
    lines.append("; addr  hex    binary           mnemonic")
    lines.append("; ─────────────────────────────────────────────")
    for i, w in enumerate(words):
        op = (w >> 12) & 0xF
        mnem = OPCODE_REV.get(op, f"OP{op:X}")
        lines.append(f";  {i:03d}  0x{w:04X}  {w:016b}  {mnem}")
    lines.append("; Raw hex for SPI upload:")
    raw = " ".join(f"0x{w:04X}" for w in words)
    lines.append(raw)
    return "\n".join(lines)


