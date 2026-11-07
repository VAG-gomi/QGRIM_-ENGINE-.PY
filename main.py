#!/usr/bin/env python3
"""QGRIM entry point.

Runs the QGRIM Engine CLI. The engine itself lives in QGRIM_ENGINE.py.
Use: python3 main.py --list | --run bell | --isa | --help
"""
from QGRIM_ENGINE import cli

if __name__ == "__main__":
    cli()
