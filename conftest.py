"""Shared helpers for the QGRIM test suite.

This file was missing from the repository, so every test module failed at
import time (``from conftest import ...``). The helpers below provide the
names the tests expect.
"""

from QGRIM_ENGINE import QGRIMSim, assemble

# Amplitudes are rounded to a 1/4096 grid after some gates, so exact
# equality with ideal values (e.g. 1/sqrt(2)) is not expected.
Q412_TOL = 0.0015

# Tolerance for statistical (sampling) assertions.
STAT_TOL = 0.05


def fresh(**kwargs):
    """Return a new simulator in the |0000> state."""
    return QGRIMSim(**kwargs)


def run(source, **kwargs):
    """Assemble ``source`` and run it on a fresh simulator."""
    sim = QGRIMSim(**kwargs)
    sim.run(assemble(source))
    return sim


def assert_norm(sim, tol=0.005):
    """Assert the state vector is normalised: sum |amp|^2 == 1."""
    norm = sum(abs(a) ** 2 for a in sim.state)
    assert abs(norm - 1.0) < tol, f"Norm = {norm:.6f}, expected 1.0"


def assert_amp(sim, index, expected, tol=Q412_TOL):
    """Assert the amplitude of basis state ``index`` equals ``expected``."""
    actual = sim.state[index]
    assert abs(actual - expected) < tol, (
        f"Amplitude at |{index:04b}> = {actual}, expected {expected}"
    )


def assert_prob(sim, index, expected, tol=0.002):
    """Assert the measurement probability of basis state ``index``."""
    actual = abs(sim.state[index]) ** 2
    assert abs(actual - expected) < tol, (
        f"P(|{index:04b}>) = {actual:.6f}, expected {expected}"
    )
