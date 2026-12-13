"""Linear algebra helpers and fidelity (Section 4).

Split verbatim from QGRIM_ENGINE.py (2026-12-13); behaviour unchanged.
"""

from __future__ import annotations
import math
from typing import List
from .isa import STATES
from .validate import _validate_state_vector


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 4: LINEAR ALGEBRA HELPERS (stdlib only — no numpy)
# ═══════════════════════════════════════════════════════════════════════════════

def _hermitian_eigenvalues(A: List[List[complex]], n: int) -> List[complex]:
    """
    Find all eigenvalues of an n×n Hermitian matrix with Jacobi rotations.

    This is a small-matrix, stdlib-only solver for the entropy path. Unlike
    power iteration plus rank-one deflation, Jacobi diagonalization retains
    repeated eigenvalues and does not depend on choosing distinct eigenvectors
    for degenerate eigenspaces. The returned values are the real diagonal of
    the converged Hermitian form; ordering is intentionally unspecified.
    """
    if n <= 0:
        return []
    if n == 1:
        return [complex(A[0][0].real)]

    B = [[complex(A[i][j]) for j in range(n)] for i in range(n)]
    scale = max((abs(B[i][j]) for i in range(n) for j in range(n)), default=0.0)
    tol = max(1e-14, scale * 1e-14)

    # A full sweep visits every off-diagonal pair. The bound is deliberately
    # generous for n <= 8, the supported entropy-matrix size.
    for _ in range(100):
        off_max = max(
            (abs(B[i][j]) for i in range(n) for j in range(i + 1, n)),
            default=0.0,
        )
        if off_max <= tol:
            break

        for p in range(n - 1):
            for q in range(p + 1, n):
                b = B[p][q]
                radius = abs(b)
                if radius <= tol:
                    continue

                a = B[p][p].real
                d = B[q][q].real
                tau = (d - a) / (2.0 * radius)
                if tau >= 0.0:
                    t = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
                else:
                    t = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c
                phase = b / radius

                # Apply the complex Jacobi similarity rotation to the two
                # affected columns/rows while preserving Hermiticity.
                for k in range(n):
                    if k == p or k == q:
                        continue
                    bkp = c * B[k][p] - s * phase.conjugate() * B[k][q]
                    bkq = s * phase * B[k][p] + c * B[k][q]
                    B[k][p], B[p][k] = bkp, bkp.conjugate()
                    B[k][q], B[q][k] = bkq, bkq.conjugate()

                app = a * c * c - 2.0 * radius * s * c + d * s * s
                aqq = d * c * c + 2.0 * radius * s * c + a * s * s
                B[p][p] = complex(app, 0.0)
                B[q][q] = complex(aqq, 0.0)
                B[p][q] = B[q][p] = 0j

    return [complex(B[i][i].real) for i in range(n)]


def fidelity(state_a: List[complex], state_b: List[complex]) -> float:
    """Fidelity F = |⟨a|b⟩|² between two finite 16-element state vectors."""
    state_a = _validate_state_vector(state_a, "state_a")
    state_b = _validate_state_vector(state_b, "state_b")
    inner = sum(state_a[i].conjugate() * state_b[i] for i in range(STATES))
    return abs(inner) ** 2


