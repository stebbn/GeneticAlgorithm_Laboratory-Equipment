from tkinter import ttk


class Table(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.tree = ttk.Treeview(self, show="headings")
        for direction in ("horizontal", "vertical"):
            horizontal = direction == "horizontal"
            scroll = ttk.Scrollbar(
                self,
                orient=direction,
                command=self.tree.xview if horizontal else self.tree.yview,
            )
            self.tree.configure(
                **{"xscrollcommand" if horizontal else "yscrollcommand": scroll.set}  # type: ignore
            )  # type: ignore
            scroll.pack(
                side="bottom" if horizontal else "right",
                fill="x" if horizontal else "y",
            )
        self.tree.pack(fill="both", expand=True)
        self.pack(fill="both", expand=True)

    def show(self, fields, rows):
        self.tree.delete(*self.tree.get_children())
        fields = tuple(fields)
        if tuple(self.tree["columns"]) != fields:
            self.tree.configure(columns=fields)
            for f in fields:
                self.tree.heading(f, text=f.replace("_", " ").capitalize())
                self.tree.column(f, width=max(90, len(f) * 9), stretch=False)
        for row in rows:
            self.tree.insert(
                "", "end", values=["" if row.get(f) is None else row[f] for f in fields]
            )
