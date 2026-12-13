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

    import tkinter as tk

    from modules.gui.research_workspace import ResearchWindow

    if os.name == "nt":
        libraries = Path(sys.base_prefix) / "tcl"
        for variable, folder, script in (
            ("TCL_LIBRARY", f"tcl{tk.TclVersion}", "init.tcl"),
            ("TK_LIBRARY", f"tk{tk.TkVersion}", "tk.tcl"),
        ):
            directory = libraries / folder
            if (directory / script).is_file():
                os.environ.setdefault(variable, str(directory))

    root = tk.Tk()
    ResearchWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
