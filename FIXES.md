# QGRIM — fixed-to-run version

Based on https://github.com/VAG-gomi/QGRIM_-ENGINE-.PY
(commit `a504f6c`), MIT licensed — see `LICENSE`. The original author's
credit line is preserved at the top of `QGRIM_ENGINE.py`.

## How to run

The engine needs only Python 3.8+ (standard library only, no pip installs):

```bash
python3 main.py --list            # list built-in circuits
python3 main.py --run bell        # run the Bell-state circuit
python3 main.py --shots bell 512  # sample it 512 times
python3 main.py                   # interactive menu
python3 QGRIM_ENGINE.py --help    # all options
```

Tests need pytest:

```bash
pip install pytest
python3 -m pytest -q
```

All 112 tests pass in this fixed version.

## What was broken, and what changed

1. **The engine could not start at all.** `QGRIM_ENGINE.py` began with an
   uncommented banner (and ended with a stray `=====` line), so importing
   it was a `SyntaxError`. The banner is now a comment and the shebang is
   the first line.
2. **The test suite could not be collected.** Every test imports helpers
   from `conftest`, but that file did not exist. `conftest.py` now provides
   `fresh`, `run`, `assert_norm`, `assert_amp`, `assert_prob`, `Q412_TOL`,
   and `STAT_TOL`. Also, `test_y_py` was renamed to `test_y.py` so pytest
   actually collects the Pauli-Y tests.
3. **`main.py` never started the engine** — it printed a placeholder
   greeting. It now delegates to the engine CLI.
4. **Assembler accepted invalid qubits.** `CNOT 0 5` or `H 7` assembled
   fine (the 16-bit fields hold 0–15) and then crashed/misbehaved at run
   time, even though tests expected an `AsmError`. The assembler now
   validates operand counts and ranges (qubits 0–3, phase index 0–15,
   basis state 0–15).
5. **`sample_circuit(..., progress=True)` crashed** — the parameter the
   tests used did not exist. It is now implemented (progress to stderr).
6. **Single-qubit entanglement entropy was very slow** (the generic
   power-iteration path; a test budgets 100 calls in under 0.5s). There is
   now an exact analytic 2×2 path when one side of the partition is a
   single qubit.
7. **Noise could recursively re-trigger itself.** The X branch of the
   depolarizing noise model called the normal X gate, which applies noise
   again. It now uses a raw X helper, like the existing raw Y/Z helpers.
8. **Bloch sphere y-component had the wrong sign** (`|+i>` reported
   y = −1 instead of +1). Fixed.
9. **CLI error handling:** unknown/incomplete options now exit with code 2
   (instead of printing the docstring and exiting 0), `--help`/`-h` works,
   bad shot counts and assembly errors in `--file` are reported cleanly
   instead of raising tracebacks.
10. **Project files:** `pyproject_toml.` (misnamed, with unused
    numpy/gdstk template dependencies) was replaced by a real
    `pyproject.toml` declaring no runtime dependencies and pytest as a
    test extra; the stale `uv.lock` was removed. `screen_shot.py` was not
    Python (it is a text screenshot), so it is now `screen_shot.txt`.

## What was deliberately NOT changed

These are correctness/claims issues, not "does it run" issues, so they are
left as the original author wrote them:

- The Grover, QFT, and teleportation built-in circuits are not fully
  correct as quantum algorithms (e.g. teleportation corrections are not
  conditioned on measurement outcomes).
- There is no cryptography in the code (no QKD/BB84/post-quantum), and
  the "QRNG" output comes from a seeded PRNG, so it is reproducible, not
  truly random.
- Amplitudes are floats rounded to a 1/4096 grid after some gates, not
  true fixed-point arithmetic, and there is no FPGA RTL/SPI code in the
  repo — those parts of the README are aspirational.

## Correctness completion (2026-12-17, second pass)

- **Grover** rewritten as a correct 3-qubit search for |101> with q3 as
  ancilla: exact CCCZ oracle/diffusion via CCX+CZ+uncompute, two
  iterations, P(marked) = 94.5% (theory), then measurement. The old
  4-qubit circuit's oracle/diffusion were approximations that did not
  amplify the marked state.
- **QFT** rewritten with exact controlled-phase decomposition
  CP(theta) = P_t(theta/2) CNOT P_t(-theta/2) CNOT P_c(theta/2);
  verified against the DFT matrix on all 8 basis inputs.
- **Teleportation** corrections fixed by deferred measurement:
  coherent CNOT/CZ before measuring q0/q1 is exactly equivalent to
  classically conditioned X/Z, so q2 ends in |+> for every outcome.
  The old circuit applied X and Z unconditionally.
- **Measurement** renormalizes after Q4.12-grid rounding so collapsed
  states stay unit-norm.
- **Hex export** now emits real Intel HEX records with checksums
  (was a commented text dump).
- **Honest labels**: QRNG circuit/README now state sampling uses a
  seeded PRNG (not genuine quantum randomness); fixed-point claims
  corrected to float amplitudes rounded to a Q4.12 grid; FPGA/RTL/SPI
  claims corrected — no RTL or loader is included, the hardware ISA
  is a design target.
- New `test_correctness.py` asserts the algorithms' mathematical
  results. Full suite: **117 tests pass** under pytest.
