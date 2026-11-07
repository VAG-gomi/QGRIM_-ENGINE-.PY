"""Tier-1 public API contract tests (13D).

Reconstructed 2026-11-07 from the 13D report and RECORD evidence.
The 12 sample_circuit tests match the evidence nodeids exactly
(see QGRIM-RECORD evidence/qgrim_sampler_test_impact_final.txt).
The remaining 34 tests cover the same four contracts described in
13D: chsh_test, bloch_sphere, and fidelity. This file is NOT claimed
to be byte-identical to the historical df48f3a file — its content was
not preserved as a snapshot in QGRIM-RECORD. It is a reconstruction
that enforces the documented contracts and must pass 46/46.

Contracts:
- sample_circuit(shots): integer, non-negative; 0 returns {}.
- chsh_test(shots_per_setting): integer, >= 1.
- bloch_sphere(q) / bloch_sphere_str(q): integer q in 0..3.
- fidelity: both vectors finite, numeric, exactly 16 elements.
The sampler progress=False ambiguity is intentionally NOT fixed here;
see test_sample.py::TestSampler::test_progress_kwarg_accepted.
"""
import math

import pytest

from QGRIM_ENGINE import BUILTIN_CIRCUITS, QGRIMSim, chsh_test, fidelity, sample_circuit

BELL_SRC = BUILTIN_CIRCUITS["bell"][1]


# --- sample_circuit: shots (12 tests, names match evidence) ---

@pytest.mark.parametrize("shots", [0, 1, 10, 1024])
def test_sample_circuit_accepts_nonnegative_integer_shots(shots):
    counts = sample_circuit(BELL_SRC, shots=shots, seed=0)
    assert sum(counts.values()) == shots


def test_sample_circuit_zero_shots_returns_empty_dict():
    assert sample_circuit(BELL_SRC, shots=0) == {}


@pytest.mark.parametrize("shots", [1.5, "10", False, None, True])
def test_sample_circuit_rejects_non_integer_shots(shots):
    with pytest.raises(TypeError):
        sample_circuit(BELL_SRC, shots=shots)


@pytest.mark.parametrize("shots", [-100, -1])
def test_sample_circuit_rejects_negative_shots(shots):
    with pytest.raises(ValueError):
        sample_circuit(BELL_SRC, shots=shots)


# --- chsh_test: shots_per_setting (10 tests) ---

@pytest.mark.parametrize("shots", [1, 10, 100])
def test_chsh_accepts_positive_shots(shots):
    result = chsh_test(shots)
    assert isinstance(result, str)
    assert "CHSH" in result


@pytest.mark.parametrize("shots", [0, -1])
def test_chsh_rejects_zero_and_negative_shots(shots):
    with pytest.raises(ValueError):
        chsh_test(shots)


@pytest.mark.parametrize("shots", [1.5, "10", False, None, True])
def test_chsh_rejects_non_integer_shots(shots):
    with pytest.raises(TypeError):
        chsh_test(shots)


# --- bloch_sphere / bloch_sphere_str (15 tests) ---

@pytest.mark.parametrize("q", [0, 1, 2, 3])
def test_bloch_accepts_valid_qubit(q):
    sim = QGRIMSim()
    x, y, z = sim.bloch_sphere(q)
    assert isinstance(x, float) and isinstance(y, float) and isinstance(z, float)
    assert x * x + y * y + z * z <= 1.0 + 1e-6


@pytest.mark.parametrize("q", [-1, 4])
def test_bloch_rejects_out_of_range_qubit(q):
    sim = QGRIMSim()
    with pytest.raises(ValueError):
        sim.bloch_sphere(q)


@pytest.mark.parametrize("q", [1.5, "0", False, None, True])
def test_bloch_rejects_non_integer_qubit(q):
    sim = QGRIMSim()
    with pytest.raises(TypeError):
        sim.bloch_sphere(q)


@pytest.mark.parametrize("q", [0, 3])
def test_bloch_str_accepts_valid_qubit(q):
    sim = QGRIMSim()
    text = sim.bloch_sphere_str(q)
    assert isinstance(text, str)
    assert f"q{q}" in text


@pytest.mark.parametrize("q", [-1, 4])
def test_bloch_str_rejects_invalid_qubit(q):
    sim = QGRIMSim()
    with pytest.raises(ValueError):
        sim.bloch_sphere_str(q)


# --- fidelity (9 tests) ---

def test_module_fidelity_identical_is_one():
    state = [1.0 + 0j] + [0j] * 15
    assert abs(fidelity(state, state) - 1.0) < 1e-9


@pytest.mark.parametrize("n", [1, 15])
def test_module_fidelity_rejects_wrong_length(n):
    state = [1.0 + 0j] + [0j] * 15
    short = state[:n]
    with pytest.raises(ValueError):
        fidelity(short, state)


@pytest.mark.parametrize("bad", [["a"] * 16, [None] * 16])
def test_module_fidelity_rejects_non_numeric(bad):
    good = [1.0 + 0j] + [0j] * 15
    with pytest.raises(TypeError):
        fidelity(bad, good)


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf")])
def test_module_fidelity_rejects_non_finite(bad_value):
    good = [1.0 + 0j] + [0j] * 15
    bad = [bad_value + 0j] + [0j] * 15
    with pytest.raises(ValueError):
        fidelity(bad, good)


def test_sim_fidelity_identical_is_one():
    sim = QGRIMSim()
    assert abs(sim.fidelity(list(sim.state)) - 1.0) < 1e-9


def test_sim_fidelity_rejects_short_state():
    sim = QGRIMSim()
    with pytest.raises(ValueError):
        sim.fidelity([1.0 + 0j])
