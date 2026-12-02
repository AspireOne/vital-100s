"""Chart for the PM2.5 readings returned by VeSync."""

import tkinter as tk
from datetime import datetime
from tkinter import ttk
from zoneinfo import ZoneInfo

from .cloud import DEVICE_TIME_ZONE, HISTORY_SAMPLE_SECONDS, SECONDS_PER_HOUR
from .theme import ACCENT, CARD, LINE, MUTED

DAY_SECONDS = 24 * SECONDS_PER_HOUR
PERIODS = {
    "Last 24 hours": DAY_SECONDS,
    "Last 7 days": 7 * DAY_SECONDS,
    "Last 4 weeks": 28 * DAY_SECONDS,
}


class HistoryTab(ttk.Frame):
    def __init__(self, parent: ttk.Notebook) -> None:
        super().__init__(parent, padding=18, style="Card.TFrame")
        self.period = tk.StringVar(value="Last 24 hours")
        self.samples: list[tuple[int, int]] = []
        self.end = 0
        self.start = 0
        header = ttk.Frame(self, style="CardBody.TFrame")
        header.pack(fill="x")
        ttk.Label(header, text="PM2.5 history", style="Heading.TLabel").pack(side="left")
        self.period_box = ttk.Combobox(
            header, textvariable=self.period, values=tuple(PERIODS), state="readonly", width=16,
        )
        self.period_box.pack(side="right")
        ttk.Label(
            self, text="VeSync cloud history · 15-minute readings", style="Hint.TLabel",
        ).pack(anchor="w", pady=(6, 14))
        self.canvas = tk.Canvas(self, background=CARD, highlightthickness=0, height=300)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.note = ttk.Label(self, style="Hint.TLabel")
        self.note.pack(anchor="w", pady=(8, 0))

    def reset(self) -> None:
        self.start = self.end = 0
        self.samples = []
        self.note.configure(text="")
        self.draw()

    def loading(self, start: int, end: int) -> None:
        if (start, end) != (self.start, self.end):
            self.samples = []
        self.start, self.end = start, end
        self.note.configure(text="Loading PM2.5 history from VeSync…")
        self.draw()

    def show(self, samples: list[tuple[int, int]]) -> None:
        self.samples = samples
        if samples:
            latest = datetime.fromtimestamp(samples[-1][0], ZoneInfo(DEVICE_TIME_ZONE))
            self.note.configure(
                text=f"{len(samples):,} readings   ·   Latest reading {latest:%d %b, %H:%M}",
            )
        else:
            self.note.configure(text="VeSync has no readings in this period.")
        self.draw()

    def show_error(self, message: str) -> None:
        if self.samples:
            message = f"{message} Showing previously fetched readings."
        self.note.configure(text=message)

    def draw(self) -> None:
        canvas = self.canvas
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 100 or height < 100:
            return
        left, top, right, bottom = 54, 29, width - 18, height - 33
        highest = max((value for _, value in self.samples), default=0)
        ceiling = max(4, ((highest + 3) // 4) * 4)
        canvas.create_text(left, 9, text="µg/m³", anchor="w", fill=MUTED)
        for step in range(5):
            y = bottom - (bottom - top) * step / 4
            canvas.create_line(left, y, right, y, fill=LINE)
            canvas.create_text(left - 9, y, text=str(ceiling * step // 4), anchor="e",
                               fill=MUTED)
        if self.end <= self.start:
            return
        timezone = ZoneInfo(DEVICE_TIME_ZONE)
        for step in range(5):
            x = left + (right - left) * step / 4
            at = datetime.fromtimestamp(self.start + (self.end - self.start) * step / 4, timezone)
            label = at.strftime("%a %H:%M" if self.end - self.start == DAY_SECONDS else "%d %b")
            anchor = "w" if step == 0 else "e" if step == 4 else "center"
            canvas.create_text(x, bottom + 17, text=label, anchor=anchor, fill=MUTED)
        previous_timestamp = None
        points = []
        for timestamp, value in self.samples:
            x = left + (right - left) * (timestamp - self.start) / (self.end - self.start)
            y = bottom - (bottom - top) * value / ceiling
            if (
                previous_timestamp is not None
                and timestamp - previous_timestamp > HISTORY_SAMPLE_SECONDS
            ):
                self._draw_segment(points)
                points = []
            points.extend((x, y))
            previous_timestamp = timestamp
        self._draw_segment(points)

    def _draw_segment(self, coordinates: list[float]) -> None:
        if len(coordinates) >= 4:
            self.canvas.create_line(*coordinates, fill=ACCENT, width=2)
        elif coordinates:
            x, y = coordinates
            self.canvas.create_oval(x - 2, y - 2, x + 2, y + 2, fill=ACCENT, outline="")
