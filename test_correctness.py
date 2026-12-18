"""Correctness tests for Grover, QFT, teleportation, and Intel HEX.

These assert the algorithms' actual mathematical results, not merely
that the circuits run.
"""
import cmath
import math

import pytest
from conftest import run
from QGRIM_ENGINE import (
    BUILTIN_CIRCUITS, QGRIMSim, assemble, hex_export, sample_circuit,
)


class TestGroverCorrectness:
    def test_marked_state_probability(self):
        """2 iterations on N=8: P(|101>) = sin^2(5*asin(1/sqrt(8))) = 0.945."""
        src = BUILTIN_CIRCUITS["grover"][1].replace(
            "MEASURE 0\nMEASURE 1\nMEASURE 2\n", "")
        sim = run(src)
        p_marked = abs(sim.state[0b101]) ** 2
        assert abs(p_marked - 0.945) < 0.01, p_marked
        # Ancilla q3 must return to |0>: no probability above index 7.
        assert sum(abs(a) ** 2 for a in sim.state[8:]) < 1e-6

    def test_grover_sampling_finds_marked(self):
        counts = sample_circuit(BUILTIN_CIRCUITS["grover"][1],
                                shots=200, seed=1)
        # outcome chars are q0,q1,q2(,q3): marked is q0=1,q1=0,q2=1
        hits = sum(c for outcome, c in counts.items()
                   if outcome[0] == "1" and outcome[1] == "0"
                   and outcome[2] == "1")
        assert hits / 200 > 0.85, counts


class TestQFTCorrectness:
    def test_qft_matches_dft_on_all_basis_inputs(self):
        qft_body = BUILTIN_CIRCUITS["qft"][1].replace("INIT\n", "")
        for v in range(8):
            sim = QGRIMSim(seed=0)
            sim.run(assemble(f"LOAD_AMP {v}\n" + qft_body))
            for y in range(8):
                expected = cmath.exp(2j * math.pi * v * y / 8) / math.sqrt(8)
                assert abs(sim.state[y] - expected) < 0.002, (v, y)
            assert sum(abs(a) ** 2 for a in sim.state[8:]) < 1e-6


class TestTeleportCorrectness:
    def test_q2_is_plus_for_every_outcome(self):
        """Deferred-measurement corrections: H on q2 then measure
        must always give 0 (q2 = |+>), whatever q0/q1 measured."""
        src = BUILTIN_CIRCUITS["teleport"][1].replace(
            "HALT", "H 2\nMEASURE 2\nHALT")
        outcomes = set()
        for seed in range(40):
            sim = QGRIMSim(seed=seed)
            sim.run(assemble(src))
            outcomes.add((sim.measurements[0], sim.measurements[1]))
            assert sim.measurements[2] == 0, (seed, sim.measurements)
        assert len(outcomes) >= 3  # genuinely varied Bell outcomes


class TestIntelHex:
    def test_records_have_valid_checksums(self):
        words = assemble(BUILTIN_CIRCUITS["counter_sum"][1]) \
            if "counter_sum" in BUILTIN_CIRCUITS else \
            assemble(BUILTIN_CIRCUITS["grover"][1])
        text = hex_export(words)
        data = bytearray()
        for line in text.splitlines():
            if not line.startswith(":"):
                continue
            record = bytes.fromhex(line[1:])
            assert sum(record) & 0xFF == 0, line  # checksum
            if record[3] == 0x00:
                data += record[4:4 + record[0]]
        recovered = [int.from_bytes(data[i:i + 2], "big")
                     for i in range(0, len(data), 2)]
        assert recovered == words
