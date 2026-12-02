"""Small Tk widgets shared by the purifier views."""

import tkinter as tk
from tkinter import ttk

from .theme import CARD, FONT, HERO, LINE


def tooltip(widget: tk.Widget, text: str) -> None:
    job = None
    popup = None

    def show() -> None:
        nonlocal job, popup
        job = None
        if popup is not None or not widget.winfo_viewable():
            return
        popup = tk.Toplevel(widget)
        popup.withdraw()
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        tk.Label(
            popup, text=text, background=HERO, foreground=CARD,
            font=(FONT, 10), justify="left", wraplength=320, padx=11, pady=8,
        ).pack()
        popup.update_idletasks()
        x = min(widget.winfo_rootx(), widget.winfo_screenwidth() - popup.winfo_reqwidth() - 8)
        y = widget.winfo_rooty() + widget.winfo_height() + 6
        if y + popup.winfo_reqheight() > widget.winfo_screenheight() - 8:
            y = widget.winfo_rooty() - popup.winfo_reqheight() - 6
        popup.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        popup.deiconify()

    def hide(_=None) -> None:
        nonlocal job, popup
        if job is not None:
            widget.after_cancel(job)
            job = None
        if popup is not None:
            popup.destroy()
            popup = None

    def queue(_=None) -> None:
        nonlocal job
        if popup is None and job is None:
            job = widget.after(500, show)

    for event in ("<Enter>", "<FocusIn>"):
        widget.bind(event, queue, add="+")
    for event in ("<Leave>", "<FocusOut>", "<ButtonPress>", "<Unmap>", "<Destroy>", "<Escape>"):
        widget.bind(event, hide, add="+")


class DeviceTable(ttk.Frame):
    HEADINGS = ("Field", "Value", "Description")
    SHARES = (26, 17)
    CELL_PAD = 8

    def __init__(self, parent: ttk.Frame) -> None:
        super().__init__(parent, style="CardBody.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.header = ttk.Frame(self, style="TableHeader.TFrame")
        self.header.grid(row=0, column=0, sticky="ew")
        for column, heading in enumerate(self.HEADINGS):
            ttk.Label(self.header, text=heading, style="TableHeader.TLabel").grid(
                row=0, column=column, sticky="w", padx=self.CELL_PAD, pady=6,
            )
        self.canvas = tk.Canvas(self, background=CARD, highlightthickness=0, height=170,
                                takefocus=True)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.body = ttk.Frame(self.canvas, style="CardBody.TFrame")
        self.body_window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.cells: list[ttk.Label] = []
        self.rows: list[tuple[str, str, str]] = []
        self.width = 0
        self.canvas.bind("<Configure>", self._resize)
        self.body.bind("<Configure>", self._update_scroll_region)
        for widget in (self.canvas, self.body):
            widget.bind("<MouseWheel>", self._scroll)
        self.canvas.bind("<Up>", lambda _: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Down>", lambda _: self.canvas.yview_scroll(1, "units"))

    def set_rows(self, rows: list[tuple[str, str, str]]) -> None:
        if rows == self.rows:
            return
        if len(rows) != len(self.rows):
            for widget in self.body.winfo_children():
                widget.destroy()
            self.cells.clear()
            for row in range(len(rows)):
                for column in range(len(self.HEADINGS)):
                    label = ttk.Label(
                        self.body, style="Hint.TLabel" if column == 2 else "Card.TLabel",
                        justify="left",
                    )
                    label.grid(
                        row=row * 2, column=column, sticky="nw", padx=self.CELL_PAD, pady=6,
                    )
                    label.bind("<MouseWheel>", self._scroll)
                    self.cells.append(label)
                tk.Frame(self.body, background=LINE, height=1).grid(
                    row=row * 2 + 1, column=0, columnspan=3, sticky="ew",
                )
            self._fit_columns()
        self.rows = rows
        for cell, value in zip(self.cells, (value for row in rows for value in row), strict=True):
            cell.configure(text=value)

    def _resize(self, event) -> None:
        if self.width != event.width:
            self.width = event.width
            self.canvas.itemconfigure(self.body_window, width=self.width)
            self._fit_columns()

    def _fit_columns(self) -> None:
        if self.width <= 1:
            return
        first, second = (round(self.width * share / 100) for share in self.SHARES)
        widths = (first, second, self.width - first - second)
        for column, width in enumerate(widths):
            for frame in (self.header, self.body):
                frame.columnconfigure(column, minsize=width)
            for cell in self.cells[column::len(self.HEADINGS)]:
                cell.configure(wraplength=max(1, width - self.CELL_PAD * 2))

    def _update_scroll_region(self, _) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _scroll(self, event) -> str:
        direction = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(direction, "units")
        return "break"
