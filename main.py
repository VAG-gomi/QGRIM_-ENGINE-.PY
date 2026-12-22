"""Entry point for QGRIM.

Previously this printed a placeholder greeting and never started the
engine. It now delegates to the engine's command-line interface, so
``python main.py --list`` / ``python main.py --run bell`` work the same
as running ``QGRIM_ENGINE.py`` directly. With no arguments, the engine
opens its interactive menu.
"""

from QGRIM_ENGINE import cli


def main():
    cli()


if __name__ == "__main__":
    main()
