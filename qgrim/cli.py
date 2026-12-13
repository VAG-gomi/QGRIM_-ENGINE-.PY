"""Save/load, interactive REPL, menus and CLI (Sections 9-12).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
import os
import sys
from typing import Dict, List, Optional, Tuple
from .assembler import AsmError, assemble, disassemble, hex_export
from .circuits import BUILTIN_CIRCUITS, chsh_test, list_circuits
from .isa import PHASE_LUT, QUBITS, STATES, WITNESS_LABELS, WITNESS_MEANING
from .simulator import QGRIMSim
from .validate import _q
from .visualize import draw_circuit, render_histogram, sample_circuit


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 9: SAVE / LOAD
# ═══════════════════════════════════════════════════════════════════════════════

def save_program(lines_buf: List[str], filename: str) -> str:
    """Save program lines to a .qasm file."""
    if not filename.endswith(".qasm"):
        filename += ".qasm"
    content = "; QGRIM program — saved by QGRIM_ENGINE.py\n"
    content += "\n".join(lines_buf) + "\n"
    try:
        with open(filename, "w") as f:
            f.write(content)
        return f"Saved to: {os.path.abspath(filename)}"
    except OSError as e:
        return f"Save failed: {e}"


def load_program(filename: str) -> Tuple[Optional[str], str]:
    """Load a .qasm file. Returns (source_text, error_message)."""
    try:
        with open(filename) as f:
            return f.read(), ""
    except OSError as e:
        return None, f"Cannot open '{filename}': {e}"


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 10: INTERACTIVE REPL
# ═══════════════════════════════════════════════════════════════════════════════

REPL_HELP = """
┌─────────────────────────────────────────────────────────────┐
│                   QGRIM Interactive REPL                     │
│                                                              │
│  One gate per line. State shows after each gate.             │
│                                                              │
│  Hardware gates (0-3 = qubit numbers):                       │
│    H 0            Hadamard                                   │
│    X 0            Pauli-X (bit-flip)                         │
│    Y 0            Pauli-Y                        [SW]        │
│    Z 0            Pauli-Z (= PHASE 0 8)                      │
│    S 0            S gate (π/2 phase)                         │
│    T 0            T gate (π/4 phase)                         │
│    SDG 0          S† gate (−π/2)                             │
│    TDG 0          T† gate (−π/4)                             │
│    PHASE 0 4      Phase gate (idx 0-15, see 'lut')           │
│    CNOT 0 1       CNOT: control=0 target=1                   │
│    CZ 0 1         Controlled-Z                   [SW]        │
│    CY 0 1         Controlled-Y                               │
│    CCX 0 1 2      Toffoli: c1=0 c2=1 target=2   [SW]        │
│    SWAP 0 1       Swap qubits                                │
│    MEASURE 0      Measure qubit 0 (collapse)                 │
│    INIT           Reset to |0000⟩                            │
│                                                              │
│  Analysis commands:                                          │
│    dump           full state vector                          │
│    prob           probability bar chart                      │
│    formula        state as ket notation                      │
│    bloch 0        Bloch sphere coords for qubit 0            │
│    entropy        entanglement entropy (q01 vs q23)          │
│    fidelity       compare to a saved snapshot                │
│    snap           save state snapshot for fidelity           │
│                                                              │
│  Program commands:                                           │
│    undo           undo last gate (restore previous state)    │
│    reset          full reset to |0000⟩                       │
│    history        show gate history                          │
│    run            enter multi-line program (type END)        │
│    load NAME      load a built-in circuit                    │
│    loadf FILE     load from .qasm file                       │
│    save FILE      save history to .qasm file                 │
│    shots N        run history as N-shot sampler              │
│    viz            draw ASCII circuit diagram                 │
│    hex            export assembled hex for FPGA              │
│    noise P        set depolarizing noise (e.g. noise 0.02)   │
│                                                              │
│  Reference:                                                  │
│    list           list built-in circuits                     │
│    lut            show phase LUT                             │
│    isa            instruction set reference                  │
│    help           this help text                             │
│    quit / exit    exit REPL                                  │
└─────────────────────────────────────────────────────────────┘
"""


def _safe_input(prompt: str) -> str:
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        return "quit"


def repl(initial_noise: float = 0.0):
    """Interactive gate-by-gate REPL with full analysis and undo."""
    print(REPL_HELP)
    sim = QGRIMSim(noise_p=initial_noise)
    history: List[str] = []          # gate lines entered
    state_stack: List[List[complex]] = [sim.snapshot()]  # for undo
    meas_stack: List[Dict[int,int]] = [{}]
    pi_stack: List[float] = [0.0]
    snapshot_state: Optional[List[complex]] = None
    print(sim.dump())

    while True:
        noise_tag = f" [noise={sim.noise_p:.3f}]" if sim.noise_p > 0 else ""
        line = _safe_input(f"\nqgrim{noise_tag}> ").strip()
        if not line:
            continue
        parts = line.split()
        cmd = parts[0].lower()

        # ── quit ──────────────────────────────────────────────────────────
        if cmd in ("quit", "exit", "q"):
            print("Goodbye.")
            break

        # ── help / reference ──────────────────────────────────────────────
        elif cmd == "help":       print(REPL_HELP)
        elif cmd == "list":       print(list_circuits())
        elif cmd == "lut":        print(_phase_lut_str())
        elif cmd == "isa":        menu_isa()

        # ── analysis ──────────────────────────────────────────────────────
        elif cmd == "dump":       print(sim.dump())
        elif cmd == "prob":       print(sim.probability_table())
        elif cmd == "formula":
            print(f"\n  |ψ⟩ = {sim.state_formula()}")
        elif cmd == "entropy":
            S = sim.entanglement_entropy([0, 1])
            print(f"\n  S(q0,q1 | q2,q3) = {S:.4f} bits")
            if S < 0.01:   print("  (product state — no entanglement)")
            elif S > 0.98: print("  (maximally entangled)")
        elif cmd == "bloch":
            q = int(parts[1]) if len(parts) > 1 else 0
            print("\n" + sim.bloch_sphere_str(q))
        elif cmd == "snap":
            snapshot_state = sim.snapshot()
            print("  Snapshot saved.")
        elif cmd == "fidelity":
            if snapshot_state is None:
                print("  No snapshot saved. Use 'snap' first.")
            else:
                F = sim.fidelity(snapshot_state)
                print(f"\n  Fidelity F = |⟨snap|ψ⟩|² = {F:.6f}")

        # ── undo ──────────────────────────────────────────────────────────
        elif cmd == "undo":
            if len(state_stack) > 1:
                state_stack.pop()
                meas_stack.pop()
                pi_stack.pop()
                if history:
                    removed = history.pop()
                    print(f"  Undone: {removed}")
                sim.state = state_stack[-1][:]
                sim.measurements = dict(meas_stack[-1])
                sim.pi = pi_stack[-1]
                sim.pc = len(history)
                sim.halted = False
                print(sim.dump())
            else:
                print("  Nothing to undo.")

        # ── reset ─────────────────────────────────────────────────────────
        elif cmd == "reset":
            sim = QGRIMSim(noise_p=sim.noise_p)
            history.clear()
            state_stack = [sim.snapshot()]
            meas_stack = [{}]
            pi_stack = [0.0]
            print("  Reset to |0000⟩.")
            print(sim.dump())

        # ── history ───────────────────────────────────────────────────────
        elif cmd == "history":
            if not history:
                print("  (no gates entered yet)")
            else:
                print("\n  Gate history:")
                for i, g in enumerate(history, 1):
                    print(f"    {i:3d}.  {g}")

        # ── viz ───────────────────────────────────────────────────────────
        elif cmd == "viz":
            if not history:
                print("  No gates to visualize.")
            else:
                src = "\n".join(history) + "\nHALT"
                try:
                    prog = assemble(src)
                    print(draw_circuit(prog, "REPL session"))
                except AsmError as e:
                    print(f"  ASM ERROR: {e}")

        # ── hex export ────────────────────────────────────────────────────
        elif cmd == "hex":
            if not history:
                print("  No gates to export.")
            else:
                src = "\n".join(history) + "\nHALT"
                try:
                    prog = assemble(src)
                    print(hex_export(prog))
                except AsmError as e:
                    print(f"  ASM ERROR: {e}")

        # ── noise ─────────────────────────────────────────────────────────
        elif cmd == "noise":
            try:
                p = float(parts[1]) if len(parts) > 1 else 0.0
                sim.noise_p = max(0.0, min(1.0, p))
                print(f"  Noise set to {sim.noise_p:.4f}")
            except ValueError:
                print("  Usage: noise <probability>  (e.g. noise 0.02)")

        # ── shots ─────────────────────────────────────────────────────────
        elif cmd == "shots":
            if not history:
                print("  No gate history. Enter some gates first.")
                continue
            n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 512
            src = "\n".join(history) + "\nHALT"
            try:
                print(f"\n  Running {n} shots...")
                counts = sample_circuit(src, shots=n, noise_p=sim.noise_p)
                print(render_histogram(counts, n))
            except AsmError as e:
                print(f"  ERROR: {e}")

        # ── run multi-line ─────────────────────────────────────────────────
        elif cmd == "run":
            print("  Enter program. Type END to run, CANCEL to abort.")
            buf = []
            while True:
                l = _safe_input("  | ").strip()
                if l.upper() == "END":
                    break
                if l.upper() == "CANCEL":
                    buf = []
                    break
                buf.append(l)
            if not buf:
                print("  Cancelled.")
                continue
            src = "\n".join(buf)
            try:
                prog = assemble(src)
                sim = QGRIMSim(noise_p=sim.noise_p)
                sim.run(prog)
                history = [l for l in buf if l.strip() and not l.strip().startswith(";")]
                state_stack = [sim.snapshot()]
                meas_stack = [dict(sim.measurements)]
                pi_stack = [sim.pi]
                print(sim.dump())
            except (AsmError, RuntimeError) as e:
                print(f"  ERROR: {e}")

        # ── load built-in ──────────────────────────────────────────────────
        elif cmd == "load":
            name = parts[1].strip() if len(parts) > 1 else ""
            if name not in BUILTIN_CIRCUITS:
                print(f"  Unknown: '{name}'. Type 'list' to see options.")
                continue
            desc, src = BUILTIN_CIRCUITS[name]
            print(f"\n  {desc}")
            print("  " + "─" * 54)
            print("  " + src.strip().replace("\n", "\n  "))
            print("  " + "─" * 54)
            try:
                prog = assemble(src)
                sim = QGRIMSim(noise_p=sim.noise_p)
                sim.run(prog)
                history = [l for l in src.splitlines()
                           if l.strip() and not l.strip().startswith(";")]
                state_stack = [sim.snapshot()]
                meas_stack = [dict(sim.measurements)]
                pi_stack = [sim.pi]
                print(sim.dump())
            except (AsmError, RuntimeError) as e:
                print(f"  ERROR: {e}")

        # ── load from file ─────────────────────────────────────────────────
        elif cmd == "loadf":
            fname = parts[1] if len(parts) > 1 else ""
            if not fname:
                print("  Usage: loadf <filename.qasm>")
                continue
            src, err = load_program(fname)
            if err:
                print(f"  {err}")
                continue
            try:
                prog = assemble(src)
                sim = QGRIMSim(noise_p=sim.noise_p)
                sim.run(prog)
                history = [l for l in src.splitlines()
                           if l.strip() and not l.strip().startswith(";")]
                state_stack = [sim.snapshot()]
                meas_stack = [dict(sim.measurements)]
                pi_stack = [sim.pi]
                print(f"  Loaded: {fname}")
                print(sim.dump())
            except (AsmError, RuntimeError) as e:
                print(f"  ERROR: {e}")

        # ── save ───────────────────────────────────────────────────────────
        elif cmd == "save":
            fname = parts[1] if len(parts) > 1 else "circuit.qasm"
            if not history:
                print("  Nothing to save.")
            else:
                msg = save_program(history, fname)
                print(f"  {msg}")

        # ── gate execution ─────────────────────────────────────────────────
        else:
            try:
                words = assemble(line)
                for w in words:
                    op = (w >> 12) & 0xF
                    if op == 0xF:  # HALT
                        sim.halted = True
                        print("  [halted]")
                        continue
                    if op == 0x6:  # INIT — reset measurement state
                        sim.measurements.clear()
                        sim.pi = 0.0
                    sim.step(w)
                history.append(line)
                state_stack.append(sim.snapshot())
                meas_stack.append(dict(sim.measurements))
                pi_stack.append(sim.pi)
                print(sim.dump())
            except (AsmError, RuntimeError) as e:
                print(f"  ERROR: {e}")
                print("  Type 'help' for valid instructions.")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 11: MAIN MENU  (Pydroid-friendly)
# ═══════════════════════════════════════════════════════════════════════════════

BANNER = r"""
  ___  ___  ___ ___ __  __
 / _ \/ __|| _ \_ _|  \/  |
| (_) | (_ ||   /| || |\/| |
 \__\_\___||_|_\___|_|  |_|
        v2.1 — Complete Edition
  Pure Python · Pydroid-ready · Stdlib only
  16 circuits · Noise · CHSH · Entropy · Bloch
"""


def _phase_lut_str() -> str:
    lines = ["\nPhase LUT (matches gate_phase.v RTL exactly):"]
    lines.append("  idx  mnemonic   angle     cos Q4.12   sin Q4.12")
    lines.append("  ─────────────────────────────────────────────────")
    names = {0:"I",2:"T",4:"S",8:"Z",12:"S†",14:"T†"}
    for i, (c, s) in enumerate(PHASE_LUT):
        ang = i * 22.5
        nm = names.get(i, f"P{i}")
        lines.append(f"  {i:2d}   {nm:<6}    {ang:5.1f}°    {_q(c):+.4f}      {_q(s):+.4f}")
    return "\n".join(lines)


def menu_run_circuit(noise_p: float = 0.0):
    print(list_circuits())
    name = _safe_input("\nEnter circuit name (blank = back): ").strip()
    if not name or name not in BUILTIN_CIRCUITS:
        if name:
            print(f"  Not found: '{name}'")
        return
    desc, src = BUILTIN_CIRCUITS[name]
    print(f"\n  {desc}")
    print("─" * 56)
    print(src)
    print("─" * 56)
    prog = assemble(src)
    sim = QGRIMSim(noise_p=noise_p)
    sim.run(prog)
    print(sim.dump())
    print(f"\n  |ψ⟩ = {sim.state_formula()}")
    print(sim.probability_table())
    S = sim.entanglement_entropy([0, 1])
    print(f"\n  Entanglement entropy S(q01|q23) = {S:.4f} bits")
    see_bloch = _safe_input("\nSee Bloch sphere for which qubit? (0-3 or blank): ").strip()
    if see_bloch.isdigit() and 0 <= int(see_bloch) < QUBITS:
        print(sim.bloch_sphere_str(int(see_bloch)))
    print(draw_circuit(prog, name))


def menu_shots(noise_p: float = 0.0):
    print(list_circuits())
    name = _safe_input("\nCircuit name: ").strip()
    if name not in BUILTIN_CIRCUITS:
        print("  Not found.")
        return
    n_str = _safe_input("Number of shots [512]: ").strip()
    n = int(n_str) if n_str.isdigit() else 512
    _, src = BUILTIN_CIRCUITS[name]
    print(f"\n  Running {n} shots on '{name}'...")
    counts = sample_circuit(src, shots=n, noise_p=noise_p)
    print(render_histogram(counts, n))


def menu_custom(noise_p: float = 0.0):
    print("\n  Type your program. Type END when done, CANCEL to abort.")
    print("  Instructions: INIT  H  X  Y  Z  S  T  CNOT  CZ  CCX  PHASE  SWAP  MEASURE  HALT")
    print("  Example:  INIT  H 0  CNOT 0 1  MEASURE 0  HALT\n")
    buf = []
    while True:
        l = _safe_input("  | ").strip()
        if l.upper() == "END":
            break
        if l.upper() == "CANCEL":
            buf = []
            break
        buf.append(l)
    if not buf:
        print("  Cancelled.")
        return
    src = "\n".join(buf)
    try:
        prog = assemble(src)
        print(f"\n  Assembled {len(prog)} instruction(s):")
        for d in disassemble(prog):
            print(d)
        print()
        print(draw_circuit(prog, "custom"))
        sim = QGRIMSim(noise_p=noise_p)
        sim.run(prog)
        print(sim.dump())
        print(f"\n  |ψ⟩ = {sim.state_formula()}")
        print(sim.probability_table())
        S = sim.entanglement_entropy([0, 1])
        print(f"\n  Entanglement entropy = {S:.4f} bits")
        do_shots = _safe_input("\nRun shot sampler? [Y/n]: ").strip().lower()
        if do_shots in ("", "y", "yes"):
            n_str = _safe_input("Shots [512]: ").strip()
            n = int(n_str) if n_str.isdigit() else 512
            counts = sample_circuit(src, shots=n, noise_p=noise_p)
            print(render_histogram(counts, n))
        do_save = _safe_input("\nSave to file? (filename or blank): ").strip()
        if do_save:
            print(save_program([l for l in buf if l.strip()], do_save))
    except (AsmError, RuntimeError) as e:
        print(f"\n  ERROR: {e}")


def menu_noise_sim():
    print(list_circuits())
    name = _safe_input("\nCircuit name: ").strip()
    if name not in BUILTIN_CIRCUITS:
        print("  Not found.")
        return
    p_str = _safe_input("Depolarizing noise probability per gate [0.01]: ").strip()
    try:
        p = float(p_str) if p_str else 0.01
    except ValueError:
        p = 0.01
    n_str = _safe_input("Shots [500]: ").strip()
    n = int(n_str) if n_str.isdigit() else 500
    _, src = BUILTIN_CIRCUITS[name]
    print(f"\n  Running '{name}' with noise p={p:.4f}  ({n} shots)...")
    counts_clean = sample_circuit(src, shots=n, noise_p=0.0)
    counts_noisy = sample_circuit(src, shots=n, noise_p=p)
    print("\n  ── CLEAN ──")
    print(render_histogram(counts_clean, n))
    print("\n  ── NOISY ──")
    print(render_histogram(counts_noisy, n))


def menu_chsh():
    n_str = _safe_input("\nShots per setting [500]: ").strip()
    n = int(n_str) if n_str.isdigit() else 500
    print(chsh_test(n))


def menu_witness():
    print("\n──── WITNESS / ODEA DECODER ────")
    print("Maps a 4-qubit measurement outcome to its Witness label.")
    print("\n  |basis⟩  Witness  Meaning")
    print("  ─────────────────────────────────────────────────────")
    for i in range(STATES):
        lbl = WITNESS_LABELS[i]
        meaning = WITNESS_MEANING[lbl]
        print(f"  |{i:04b}⟩    {lbl}       {meaning}")


def menu_isa():
    print("""
═══ QGRIM v2.1 INSTRUCTION SET ════════════════════════════════════════════
 Encoding:  [15:12] opcode  |  [11:8] A  |  [7:4] B  |  [3:0] IMM

 Hardware ISA (runs on FPGA chip):
  Opcode  Mnemonic    Operands        Description
  ──────  ──────────  ──────────────  ─────────────────────────────────────
  0x0     NOP         —               One cycle of nothing
  0x1     H           q               Hadamard gate on qubit q
  0x2     X           q               Pauli-X (bit flip)
  0x3     CNOT        c  t            Controlled-NOT  control=c  target=t
  0x4     MEASURE     q               Born-rule collapse, latch to MEAS_OUT
  0x5     PHASE       q  idx          Multiply |1⟩_q by e^{i·idx·π/8}
  0x6     INIT        —               Reset state vector to |0000⟩
  0x7     SWAP        a  b            Swap qubits a and b
  0x8     LOAD_AMP    basis           Collapse to single basis |basis⟩
  0x9     TRACE       —               Snapshot (PC, MEAS_OUT, PI) to log
  0xE     WAIT        n               Idle n cycles (hardware sync)
  0xF     HALT        —               Stop, set DONE, raise IRQ

 Software-only extensions (simulator only — not sent to FPGA):
  0xA     Y           q               Pauli-Y gate
  0xB     CZ          c  t            Controlled-Z
  0xC     CCX         c1  c2  target  Toffoli gate  (c1=A, c2=B, t=IMM)
  0xD     RZ          q  idx          Alias for PHASE (float-exact intent)
  NOP IMM=1 IFX       m  q            Simulator-only X(q) if measurement m == 1
  NOP IMM=2 IFZ       m  q            Simulator-only Z(q) if measurement m == 1
  NOP IMM=3 MARK      basis           Simulator-only phase flip of one basis state
  NOP IMM=4 REFLECT   basis           Simulator-only reflection about one basis state

 Macro aliases (assembler expands to ISA words):
  S  q                S gate = PHASE q 4      (π/2)
  T  q                T gate = PHASE q 2      (π/4)
  Z  q                Z gate = PHASE q 8      (π)
  SDG q               S† gate = PHASE q 12    (−π/2)
  TDG q               T† gate = PHASE q 14    (−π/4)
  CX  c t             CNOT alias
  NOT q               X alias
  CY  c t             Controlled-Y  (expands to 3 instructions)
  CH  c t             Controlled-H  (expands to 7 instructions)
  TOFFOLI c1 c2 t     CCX alias

 Phase LUT index → angle:
  0→0°  1→π/8  2→π/4(T)  4→π/2(S)  8→π(Z)  12→−π/2(S†)  14→−π/4(T†)

 SPI Register Map (for real hardware):
  0x00 CTRL (START/RESET)  0x08 PI_REG  0x0C MEAS_OUT  0x10 STATUS
  0x14 PC_REG  0x1C VERSION(0x0210)  0x20 PGM_PAGE  0x80+ PGM_DATA
  0xC0+ SV_BASE (state vector, 2×Q4.12 per amplitude)
═══════════════════════════════════════════════════════════════════════════════
""")


def menu_chip_info():
    print("""
═══ QGRIM v2.1 CHIP INFORMATION ═══════════════════════════════════════════
 Target:        iCE40HX1K (iCEstick evaluation board)
 Clock:         SB_HFOSC → 48 MHz → /4 → 12 MHz system clock
 Qubits:        4 (state vector: 16 × 32-bit complex amplitudes, Q4.12)
 Program mem:   256 × 16-bit instructions (1 BRAM on iCE40)
 Gate cycles (at 12 MHz system clock):
   H           41 cycles   (~3.4 µs)
   X           18 cycles   (~1.5 µs)
   CNOT        26 cycles   (~2.2 µs)
   PHASE       65 cycles   (~5.4 µs)
   MEASURE     90 cycles   (~7.5 µs)
   INIT        18 cycles   (~1.5 µs)
 RTL modules:   12 Verilog files in qgrim/rtl/
 Three structural fixes vs v2.0 audit:
   Fix 1 — spi_bram_bridge.v: atomic write (no partial-byte BRAM writes)
   Fix 2 — measurement_unit.v: correct Born rule (|a|² accumulation)
   Fix 3 — pair_addr_gen.v: gate-correct paired addressing (XOR partner)
 Host interface: SPI Mode 0, 6-byte fixed packets, 1 MHz max
 Toolchain:     yosys → nextpnr-ice40 → icepack → iceprog
 Build:         cd qgrim && make
 Flash:         cd qgrim && make prog   (requires icestick connected)
 Sim verify:    cd qgrim/host && python3 QGRIM_ENGINE.py --run bell
═══════════════════════════════════════════════════════════════════════════════
""")


def menu_bloch(noise_p: float = 0.0):
    print(list_circuits())
    name = _safe_input("\nCircuit name (or blank for current state): ").strip()
    if name and name not in BUILTIN_CIRCUITS:
        print(f"  Not found: '{name}'")
        return
    if name:
        _, src = BUILTIN_CIRCUITS[name]
        prog = assemble(src)
        sim = QGRIMSim(noise_p=noise_p)
        sim.run(prog)
    else:
        sim = QGRIMSim()
    for q in range(QUBITS):
        print(sim.bloch_sphere_str(q))
        print()


def menu_entropy(noise_p: float = 0.0):
    print(list_circuits())
    name = _safe_input("\nCircuit name: ").strip()
    if name not in BUILTIN_CIRCUITS:
        print(f"  Not found: '{name}'")
        return
    _, src = BUILTIN_CIRCUITS[name]
    prog = assemble(src)
    sim = QGRIMSim(noise_p=noise_p)
    sim.run(prog)
    print(sim.dump())
    print(f"\n  State formula: {sim.state_formula()}")
    print()
    print("  Von Neumann entanglement entropy across all single-qubit cuts:")
    print("  ─────────────────────────────────────────────────────────────")
    # All single-qubit bipartitions — these reveal which pairs are entangled
    for q in range(QUBITS):
        S = sim.entanglement_entropy([q])
        rest = [r for r in range(QUBITS) if r != q]
        label_b = "".join(f"q{r}" for r in rest)
        bar_len = int(S * 20)
        bar = "█" * bar_len + "░" * (20 - bar_len)
        note = ""
        if S > 0.95:   note = "  ← maximally entangled"
        elif S > 0.1:  note = "  ← partially entangled"
        else:          note = "  ← separable (no entanglement)"
        print(f"  S(q{q} | {label_b}) = {S:.4f} bits  {bar}{note}")
    print()
    print("  Two-qubit partition cuts:")
    print("  ─────────────────────────────────────────────────────────────")
    for partition in ([0, 1], [0, 2], [0, 3]):
        S = sim.entanglement_entropy(partition)
        rest = [q for q in range(QUBITS) if q not in partition]
        label_a = "".join(f"q{q}" for q in partition)
        label_b = "".join(f"q{q}" for q in rest)
        print(f"  S({label_a} | {label_b}) = {S:.4f} bits")


def menu_viz(noise_p: float = 0.0):
    print(list_circuits())
    name = _safe_input("\nCircuit name: ").strip()
    if name not in BUILTIN_CIRCUITS:
        print(f"  Not found: '{name}'")
        return
    _, src = BUILTIN_CIRCUITS[name]
    prog = assemble(src)
    print(draw_circuit(prog, name))
    desc, _ = BUILTIN_CIRCUITS[name]
    print(f"\n  {desc}")
    for d in disassemble(prog):
        print(d)


def menu_hex(noise_p: float = 0.0):
    print(list_circuits())
    name = _safe_input("\nCircuit name: ").strip()
    if name not in BUILTIN_CIRCUITS:
        print(f"  Not found: '{name}'")
        return
    _, src = BUILTIN_CIRCUITS[name]
    prog = assemble(src)
    print(hex_export(prog))
    do_save = _safe_input("\nSave hex to file? (filename or blank): ").strip()
    if do_save:
        fname = do_save if "." in do_save else do_save + ".hex"
        try:
            with open(fname, "w") as f:
                f.write(hex_export(prog))
            print(f"  Saved to: {os.path.abspath(fname)}")
        except OSError as e:
            print(f"  Save failed: {e}")


def main_menu():
    """Top-level menu — works on Pydroid and desktop."""
    print(BANNER)
    # Noise level persists across menu choices
    noise_p: float = 0.0

    def n(): return noise_p

    options = [
        ("Run a built-in circuit",               lambda: menu_run_circuit(n())),
        ("Shot sampler (N-run histogram)",         lambda: menu_shots(n())),
        ("Enter a custom circuit",                 lambda: menu_custom(n())),
        ("Interactive gate REPL",                  lambda: repl(n())),
        ("Noise simulation (clean vs noisy)",      lambda: menu_noise_sim()),
        ("CHSH Bell inequality test",              lambda: menu_chsh()),
        ("Entanglement entropy",                   lambda: menu_entropy(n())),
        ("Bloch sphere viewer",                    lambda: menu_bloch(n())),
        ("Circuit visualizer (ASCII diagram)",     lambda: menu_viz(n())),
        ("Hex export for FPGA",                    lambda: menu_hex(n())),
        ("Witness / ODEA decoder table",           lambda: menu_witness()),
        ("Instruction set reference",              lambda: menu_isa()),
        ("Chip information & register map",        lambda: menu_chip_info()),
        ("Phase LUT reference",                    lambda: print(_phase_lut_str())),
    ]

    while True:
        print("\n" + "═" * 46)
        print("  QGRIM Engine — Main Menu"
              + (f"  [noise={noise_p:.3f}]" if noise_p > 0 else ""))
        print("═" * 46)
        for i, (label, _) in enumerate(options, 1):
            print(f"  {i:2d}.  {label}")
        print("  ─────────────────────────────────────────")
        print("   N.  Set noise level (depolarizing)")
        print("   0.  Exit")
        print("─" * 46)
        choice = _safe_input(f"Choose [0-{len(options)}]: ").strip()
        if choice == "0":
            print("Goodbye.")
            break
        elif choice.lower() == "n":
            p_str = _safe_input("Noise probability per gate (0 = off): ").strip()
            try:
                noise_p = float(p_str)
                noise_p = max(0.0, min(1.0, noise_p))
                print(f"  Noise set to {noise_p:.4f}")
            except ValueError:
                print("  Invalid number.")
        else:
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(options):
                    options[idx][1]()
                else:
                    print("  Invalid choice.")
            except ValueError:
                print("  Please type a number.")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 12: COMMAND-LINE INTERFACE
# ═══════════════════════════════════════════════════════════════════════════════

def cli():
    args = sys.argv[1:]

    # Parse optional --noise flag
    noise_p = 0.0
    filtered = []
    i = 0
    while i < len(args):
        if args[i] == "--noise" and i + 1 < len(args):
            try:
                noise_p = float(args[i + 1])
            except ValueError:
                pass
            i += 2
        else:
            filtered.append(args[i])
            i += 1
    args = filtered

    if not args:
        main_menu()
        return

    if args[0] == "--run" and len(args) >= 2:
        name = args[1]
        if name not in BUILTIN_CIRCUITS:
            print(f"Unknown circuit '{name}'. Options:\n" + list_circuits())
            sys.exit(1)
        desc, src = BUILTIN_CIRCUITS[name]
        print(f"\n{desc}")
        prog = assemble(src)
        sim = QGRIMSim(noise_p=noise_p)
        sim.run(prog)
        print(sim.dump())
        print(f"\n|ψ⟩ = {sim.state_formula()}")
        print(sim.probability_table())

    elif args[0] == "--shots" and len(args) >= 2:
        name = args[1]
        n = int(args[2]) if len(args) >= 3 else 512
        if name not in BUILTIN_CIRCUITS:
            print(f"Unknown circuit '{name}'.")
            sys.exit(1)
        _, src = BUILTIN_CIRCUITS[name]
        counts = sample_circuit(src, shots=n, noise_p=noise_p)
        print(render_histogram(counts, n))

    elif args[0] == "--viz" and len(args) >= 2:
        name = args[1]
        if name not in BUILTIN_CIRCUITS:
            print(f"Unknown circuit '{name}'.")
            sys.exit(1)
        _, src = BUILTIN_CIRCUITS[name]
        prog = assemble(src)
        print(draw_circuit(prog, name))
        for d in disassemble(prog):
            print(d)

    elif args[0] == "--chsh":
        n = int(args[1]) if len(args) >= 2 else 500
        print(chsh_test(n))

    elif args[0] == "--entropy" and len(args) >= 2:
        name = args[1]
        if name not in BUILTIN_CIRCUITS:
            print(f"Unknown circuit '{name}'.")
            sys.exit(1)
        _, src = BUILTIN_CIRCUITS[name]
        prog = assemble(src)
        sim = QGRIMSim(noise_p=noise_p)
        sim.run(prog)
        S = sim.entanglement_entropy([0, 1])
        print(f"Entanglement entropy S(q01|q23) = {S:.4f} bits")

    elif args[0] == "--file" and len(args) >= 2:
        src, err = load_program(args[1])
        if err:
            print(err)
            sys.exit(1)
        prog = assemble(src)
        sim = QGRIMSim(noise_p=noise_p)
        sim.run(prog)
        print(sim.dump())
        print(f"\n|ψ⟩ = {sim.state_formula()}")
        print(sim.probability_table())

    elif args[0] == "--repl":
        repl(noise_p)

    elif args[0] == "--list":
        print(list_circuits())

    elif args[0] == "--isa":
        menu_isa()

    elif args[0] == "--chip":
        menu_chip_info()

    elif args[0] == "--hex" and len(args) >= 2:
        name = args[1]
        if name not in BUILTIN_CIRCUITS:
            print(f"Unknown circuit '{name}'.")
            sys.exit(1)
        _, src = BUILTIN_CIRCUITS[name]
        prog = assemble(src)
        print(hex_export(prog))

    else:
        print(__doc__)
        sys.exit(0)


