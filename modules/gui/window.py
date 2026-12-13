import os
import sys
import tkinter as tk
from pathlib import Path

from modules.gui.research_workspace import ResearchWindow


def launch():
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
