import os
import subprocess
import sys
from pathlib import Path


def main():
    if sys.prefix == sys.base_prefix:
        project = Path(__file__).resolve().parent
        interpreter = (
            project
            / ".venv"
            / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        )
        if interpreter.is_file():
            raise SystemExit(
                subprocess.call(
                    [str(interpreter), str(project / "main.py"), *sys.argv[1:]]
                )
            )

    from modules.gui.window import launch

    launch()


if __name__ == "__main__":
    main()
