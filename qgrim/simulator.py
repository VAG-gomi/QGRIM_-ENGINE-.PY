"""Simulator core: QGRIMSim state-vector engine (Section 3).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from .analysis import _hermitian_eigenvalues
from .isa import PHASE_LUT, QUBITS, STATES, WITNESS_LABELS
from .validate import _q, _q_complex, _validate_noise_probability, _validate_qubit_index, _validate_state_vector


@dataclass
class QGRIMSim:
    """
    Pure-Python model of the QGRIM v2.1 core.

    Mirrors the RTL at the algorithmic level:
      - Q4.12 fixed-point arithmetic throughout (same as FPGA)
      - Born-rule measurement with wavefunction collapse
      - Paired-addressing gate traversal (matches pair_addr_gen.v)
      - Depolarizing noise model (noise_p > 0 to enable)
      - Software extension gates: Y, CZ, Toffoli (CCX)
    """
    seed: int = 0xACE1
    noise_p: float = 0.0   # per-gate depolarizing error probability
    state: List[complex] = field(default_factory=lambda: [0j] * STATES)
    pc: int = 0
    halted: bool = False
    measurements: Dict[int, int] = field(default_factory=dict)
    pi: float = 0.0
    trace: List[Tuple[int, int, float]] = field(default_factory=list)
    _rng: random.Random = field(default_factory=random.Random)
    _noise_active: bool = field(default=False, init=False, repr=False)

    def __post_init__(self):
        self.noise_p = _validate_noise_probability(self.noise_p)
        self._rng = random.Random(self.seed)
        self.state[0] = 1.0 + 0j   # |0000⟩

    # ── reset ──────────────────────────────────────────────────────────────────

    def reset(self):
        """Reset to |0000⟩ and clear all registers."""
        self.state = [0j] * STATES
        self.state[0] = 1.0 + 0j
        self.pc = 0
        self.halted = False
        self.measurements.clear()
        self.pi = 0.0
        self.trace.clear()
        self._noise_active = False

    def clone(self) -> "QGRIMSim":
        """Return a deep copy of this simulator state."""
        s = QGRIMSim(seed=self.seed, noise_p=self.noise_p)
        s.state = self.state[:]
        s.pc = self.pc
        s.halted = self.halted
        s.measurements = dict(self.measurements)
        s.pi = self.pi
        s.trace = list(self.trace)
        s._noise_active = self._noise_active
        s._rng = random.Random(self._rng.random())
        return s

    # ── noise ──────────────────────────────────────────────────────────────────

    def _apply_noise(self, qubits: List[int]):
        """Apply one non-recursive depolarizing decision per affected qubit."""
        if self.noise_p <= 0.0 or self._noise_active:
            return
        self._noise_active = True
        try:
            for q in qubits:
                r = self._rng.random()
                if r < self.noise_p / 3:
                    self._pauli_x(q)
                elif r < 2 * self.noise_p / 3:
                    self._pauli_y_raw(q)   # raw avoids Q4.12 quantise overhead
                elif r < self.noise_p:
                    self._phase_raw(q, 8)  # Z
        finally:
            self._noise_active = False

    def _pauli_y_raw(self, q: int):
        """Y gate without quantization (noise helper)."""
        new = [0j] * STATES
        mask = 1 << q
        for i in range(STATES):
            if not (i & mask):
                j = i | mask
                new[i] = -1j * self.state[j]
                new[j] =  1j * self.state[i]
        self.state = new

    def _phase_raw(self, q: int, idx: int):
        """PHASE gate without quantization (noise helper)."""
        cos_v, sin_v = PHASE_LUT[idx & 0xF]
        factor = complex(cos_v, sin_v)
        mask = 1 << q
        for i in range(STATES):
            if i & mask:
                self.state[i] *= factor

    # ── hardware ISA gates ─────────────────────────────────────────────────────

    def _init_gate(self):
        self.state = [0j] * STATES
        self.state[0] = 1.0 + 0j

    def _hadamard(self, q: int):
        new = self.state[:]
        mask = 1 << q
        inv_sqrt2 = 1.0 / math.sqrt(2)
        for i in range(STATES):
            if i & mask:
                continue
            j = i | mask
            a, b = self.state[i], self.state[j]
            s = (a + b) * inv_sqrt2
            d = (a - b) * inv_sqrt2
            new[i] = _q(s.real) + 1j * _q(s.imag)
            new[j] = _q(d.real) + 1j * _q(d.imag)
        self.state = new
        self._apply_noise([q])

    def _pauli_x(self, q: int):
        new = self.state[:]
        mask = 1 << q
        for i in range(STATES):
            if not (i & mask):
                j = i | mask
                new[i], new[j] = self.state[j], self.state[i]
        self.state = new
        self._apply_noise([q])

    def _cnot(self, c: int, t: int):
        new = self.state[:]
        cmask, tmask = 1 << c, 1 << t
        for i in range(STATES):
            if (i & tmask) or not (i & cmask):
                continue
            j = i | tmask
            new[i], new[j] = self.state[j], self.state[i]
        self.state = new
        self._apply_noise([c, t])

    def _phase(self, q: int, idx: int):
        cos_v, sin_v = PHASE_LUT[idx & 0xF]
        factor = complex(_q(cos_v), _q(sin_v))
        mask = 1 << q
        for i in range(STATES):
            if i & mask:
                v = self.state[i] * factor
                self.state[i] = _q(v.real) + 1j * _q(v.imag)
        self._apply_noise([q])

    def _swap(self, a: int, b: int):
        ma, mb = 1 << a, 1 << b
        new = self.state[:]
        for i in range(STATES):
            ba, bb = bool(i & ma), bool(i & mb)
            if ba == bb:
                continue
            j = i & ~ma & ~mb
            if ba: j |= mb
            if bb: j |= ma
            if j > i:
                new[i], new[j] = self.state[j], self.state[i]
        self.state = new
        self._apply_noise([a, b])

    def _load_amp(self, basis: int):
        self.state = [0j] * STATES
        if 0 <= basis < STATES:
            self.state[basis] = 1.0 + 0j

    def _measure(self, q: int) -> int:
        mask = 1 << q
        p0 = sum(abs(a) ** 2 for i, a in enumerate(self.state) if not (i & mask))
        bit = 0 if self._rng.random() < p0 else 1
        keep = p0 if bit == 0 else max(1.0 - p0, 0.0)
        norm = math.sqrt(keep) if keep > 1e-12 else 1.0
        new = []
        for i, a in enumerate(self.state):
            if ((i & mask) >> q) == bit:
                v = a / norm
                new.append(_q(v.real) + 1j * _q(v.imag))
            else:
                new.append(0j)
        self.state = new
        self.measurements[q] = bit
        self.pi = _q(self.pi + (16 / 4096))
        return bit

    # ── software extension gates ───────────────────────────────────────────────

    def _pauli_y(self, q: int):
        """Pauli-Y: Y|0⟩ = i|1⟩, Y|1⟩ = -i|0⟩"""
        new = [0j] * STATES
        mask = 1 << q
        for i in range(STATES):
            if not (i & mask):
                j = i | mask
                new[i] = _q_complex(-1j * self.state[j])
                new[j] = _q_complex( 1j * self.state[i])
        self.state = new
        self._apply_noise([q])

    def _cz(self, c: int, t: int):
        """Controlled-Z: flip sign of |11⟩ component."""
        cmask, tmask = 1 << c, 1 << t
        for i in range(STATES):
            if (i & cmask) and (i & tmask):
                self.state[i] = -self.state[i]
        self._apply_noise([c, t])

    def _ccx(self, c1: int, c2: int, t: int):
        """Toffoli / CCX: flip target iff both controls are |1⟩."""
        new = self.state[:]
        c1m, c2m, tm = 1 << c1, 1 << c2, 1 << t
        for i in range(STATES):
            if (i & tm) or not (i & c1m) or not (i & c2m):
                continue
            j = i | tm
            new[i], new[j] = self.state[j], self.state[i]
        self.state = new
        self._apply_noise([c1, c2, t])

    # ── execution ──────────────────────────────────────────────────────────────

    def step(self, instr: int) -> bool:
        op  = (instr >> 12) & 0xF
        a   = (instr >>  8) & 0xF
        b   = (instr >>  4) & 0xF
        imm =  instr        & 0xF

        if   op == 0x0:
            if imm == 1 and self.measurements.get(a, 0) == 1:
                self._pauli_x(b)
            elif imm == 2 and self.measurements.get(a, 0) == 1:
                self._phase(b, 8)                       # conditional Z
            elif imm == 3:
                self.state[a] = -self.state[a]          # MARK basis [SW]
            elif imm == 4:
                for i in range(STATES):
                    if i != a:
                        self.state[i] = -self.state[i]  # REFLECT basis [SW]
        elif op == 0x1: self._hadamard(a)             # H
        elif op == 0x2: self._pauli_x(a)              # X
        elif op == 0x3: self._cnot(a, b)              # CNOT
        elif op == 0x4: self._measure(a)              # MEASURE
        elif op == 0x5: self._phase(a, imm)           # PHASE
        elif op == 0x6: self._init_gate()             # INIT
        elif op == 0x7: self._swap(a, b)              # SWAP
        elif op == 0x8: self._load_amp(a)             # LOAD_AMP
        elif op == 0x9:
            meas_int = sum(v << k for k, v in self.measurements.items())
            self.trace.append((self.pc, meas_int, self.pi))
        elif op == 0xA: self._pauli_y(a)              # Y  [SW]
        elif op == 0xB: self._cz(a, b)               # CZ [SW]
        elif op == 0xC: self._ccx(a, b, imm)         # CCX/Toffoli [SW]
        elif op == 0xD: self._phase(a, imm)           # RZ [SW] — same as PHASE
        elif op == 0xE: pass                          # WAIT
        elif op == 0xF:
            self.halted = True
            return False
        else:
            raise RuntimeError(f"Unknown opcode 0x{op:X} at PC={self.pc}")
        self.pc += 1
        return True

    def run(self, program: List[int], max_cycles: int = 10_000):
        self.pc = 0
        self.halted = False
        for _ in range(max_cycles):
            if self.pc >= len(program) or self.halted:
                break
            if not self.step(program[self.pc]):
                break

    # ── analysis helpers ───────────────────────────────────────────────────────

    def state_formula(self, threshold: float = 1e-3) -> str:
        """Return state as ket sum: e.g. '0.707|00⟩ + 0.707|11⟩'"""
        terms = []
        for i, a in enumerate(self.state):
            mag = abs(a)
            if mag < threshold:
                continue
            ket = f"|{i:04b}⟩"
            phase_ang = math.atan2(a.imag, a.real)
            if abs(a.imag) < 1e-4:
                coeff = f"{a.real:+.4f}"
            elif abs(a.real) < 1e-4:
                coeff = f"{a.imag:+.4f}i"
            else:
                coeff = f"({a.real:+.4f}{a.imag:+.4f}i)"
            terms.append(f"{coeff}{ket}")
        if not terms:
            return "0"
        return " ".join(terms).lstrip("+").replace(" +", " + ").replace(" -", " - ")

    def bloch_sphere(self, q: int) -> Tuple[float, float, float]:
        """
        Compute Bloch sphere (x, y, z) for qubit q via reduced density matrix.
        Returns (x, y, z) where x²+y²+z² ≤ 1 (= 1 for pure single-qubit state).
        """
        q = _validate_qubit_index(q)
        mask = 1 << q
        rho00 = rho01 = rho10 = rho11 = 0j
        for i in range(STATES):
            for j in range(STATES):
                if (i & ~mask) != (j & ~mask):
                    continue
                bi = (i >> q) & 1
                bj = (j >> q) & 1
                val = self.state[i] * self.state[j].conjugate()
                if bi == 0 and bj == 0:   rho00 += val
                elif bi == 0 and bj == 1: rho01 += val
                elif bi == 1 and bj == 0: rho10 += val
                else:                     rho11 += val
        x = 2.0 * rho01.real
        y = -2.0 * rho01.imag
        z = (rho00 - rho11).real
        return float(x), float(y), float(z)

    def bloch_sphere_str(self, q: int) -> str:
        """Human-readable Bloch sphere display for qubit q."""
        x, y, z = self.bloch_sphere(q)
        r = math.sqrt(x*x + y*y + z*z)
        theta = math.degrees(math.acos(max(-1.0, min(1.0, z / r)))) if r > 1e-6 else 0.0
        phi = math.degrees(math.atan2(y, x))
        lines = [
            f"Bloch sphere for q{q}:",
            f"  x = {x:+.4f}   ⟨X⟩",
            f"  y = {y:+.4f}   ⟨Y⟩",
            f"  z = {z:+.4f}   ⟨Z⟩",
            f"  |r| = {r:.4f}  θ = {theta:.1f}°  φ = {phi:.1f}°",
        ]
        if r < 0.01:
            lines.append("  (maximally mixed — qubit is entangled with others)")
        elif r > 0.98:
            if z > 0.9:   lines.append("  ≈ |0⟩  (north pole)")
            elif z < -0.9: lines.append("  ≈ |1⟩  (south pole)")
            elif abs(x-1)<0.1: lines.append("  ≈ |+⟩  (equator, x=+1)")
            elif abs(x+1)<0.1: lines.append("  ≈ |−⟩  (equator, x=-1)")
            elif abs(y-1)<0.1: lines.append("  ≈ |+i⟩ (equator, y=+1)")
            elif abs(y+1)<0.1: lines.append("  ≈ |−i⟩ (equator, y=-1)")
        return "\n".join(lines)

    def entanglement_entropy(self, partition_a: Optional[List[int]] = None) -> float:
        """
        Von Neumann entropy of reduced density matrix for partition A
        (traces out partition B = all other qubits).
        Default partition: A = {q0, q1}, B = {q2, q3}.
        Returns entropy in bits (log base 2).
        Uses Schmidt decomposition via SVD of reshaped amplitude matrix.
        """
        if partition_a is None:
            partition_a = [0, 1]
        else:
            try:
                partition_a = list(partition_a)
            except TypeError as exc:
                raise TypeError(
                    "partition_a must be an iterable of integer qubit indices"
                ) from exc
            if any(isinstance(q, bool) or not isinstance(q, int)
                   for q in partition_a):
                raise TypeError(
                    "partition_a must contain only integer qubit indices"
                )
            if any(q < 0 or q >= QUBITS for q in partition_a):
                raise ValueError(
                    f"partition_a qubits must be in range 0-{QUBITS - 1}"
                )
            if len(set(partition_a)) != len(partition_a):
                raise ValueError("partition_a must not contain duplicate qubits")
        # Build amplitude matrix: rows = A-subspace, cols = B-subspace
        a_bits = partition_a
        b_bits = [q for q in range(QUBITS) if q not in a_bits]
        dim_a = 1 << len(a_bits)
        dim_b = 1 << len(b_bits)

        # Map basis index → (a_index, b_index)
        M = [[0j] * dim_b for _ in range(dim_a)]
        for idx in range(STATES):
            a_idx = sum(((idx >> q) & 1) << k for k, q in enumerate(a_bits))
            b_idx = sum(((idx >> q) & 1) << k for k, q in enumerate(b_bits))
            M[a_idx][b_idx] = self.state[idx]

        # Singular values of M are the nonzero eigenvalues of either M†M
        # or MM†.  Use the smaller side to keep the eigensolver problem small.
        if dim_a < dim_b:
            # Reduced matrix on partition A: G = M M† (dim_a × dim_a).
            G = [[sum(M[i][k] * M[j][k].conjugate() for k in range(dim_b))
                  for j in range(dim_a)] for i in range(dim_a)]
            gram_dim = dim_a
        else:
            # Reduced matrix on complementary partition B: G = M†M.
            G = [[sum(M[k][i].conjugate() * M[k][j] for k in range(dim_a))
                  for j in range(dim_b)] for i in range(dim_b)]
            gram_dim = dim_b

        # Find eigenvalues of Hermitian G via power iteration + deflation
        eigenvalues = _hermitian_eigenvalues(G, gram_dim)
        eigenvalues = [max(0.0, e.real) for e in eigenvalues]

        # Von Neumann entropy S = -Σ λ log₂(λ)
        S = 0.0
        for lam in eigenvalues:
            if lam > 1e-12:
                S -= lam * math.log2(lam)
        return S

    def fidelity(self, other_state: List[complex]) -> float:
        """Fidelity F = |⟨ψ|φ⟩|² between this state and another."""
        other_state = _validate_state_vector(other_state, "other_state")
        inner = sum(self.state[i].conjugate() * other_state[i] for i in range(STATES))
        return abs(inner) ** 2

    # ── output ─────────────────────────────────────────────────────────────────

    def dump(self) -> str:
        lines = []
        lines.append("╔══════════════════════════════════════════════════╗")
        lines.append("║              QGRIM STATE VECTOR                  ║")
        lines.append("╠══════════════════════════════════════════════════╣")
        non_zero = [(i, a) for i, a in enumerate(self.state) if abs(a) > 1e-4]
        if not non_zero:
            lines.append("║  (zero state — all amplitudes are zero)          ║")
        else:
            for i, a in non_zero:
                prob = abs(a) ** 2
                bar = "█" * int(prob * 16)
                w_lbl = WITNESS_LABELS[i]
                lines.append(
                    f"║  |{i:04b}⟩  {a.real:+.4f}{a.imag:+.4f}i"
                    f"  P={prob:.3f}  {bar:<16}  [{w_lbl}]"
                )
        lines.append("╠══════════════════════════════════════════════════╣")
        if self.measurements:
            mlines = "  ".join(f"q{k}={v}" for k, v in sorted(self.measurements.items()))
            lines.append(f"║  Measured:  {mlines}")
        lines.append(f"║  π-reg: {self.pi:.4f}  ({int(self.pi * 4096):#06x})")
        lines.append(f"║  PC: {self.pc}  HALTED: {self.halted}"
                     + (f"  NOISE: {self.noise_p:.3f}" if self.noise_p > 0 else ""))
        lines.append("╚══════════════════════════════════════════════════╝")
        return "\n".join(lines)

    def probability_table(self) -> str:
        lines = ["\nProbability distribution:"]
        for i, a in enumerate(self.state):
            prob = abs(a) ** 2
            bar_len = int(prob * 30)
            bar = "▓" * bar_len + "░" * (30 - bar_len)
            w = WITNESS_LABELS[i]
            lines.append(f"  |{i:04b}⟩  {bar}  {prob*100:5.1f}%  [{w}]")
        return "\n".join(lines)

    def snapshot(self) -> List[complex]:
        return self.state[:]


