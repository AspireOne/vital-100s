"""The desktop app's palette, typography, and shared widget styles."""

import tkinter as tk
from math import ceil, sqrt
from tkinter import ttk

BACKGROUND = "#f3f5f2"
CARD = "#ffffff"
INK = "#162c29"
MUTED = "#526660"
LINE = "#dce5df"
ACCENT = "#17654f"
MINT = "#e3f2e9"
HERO = "#173b34"
HERO_MUTED = "#b5d3c7"
FONT = "Segoe UI"


class DesktopTheme:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        # Tk owns the widget elements, but Python must keep the images alive.
        self.images: list[tk.PhotoImage] = []
        self._configure()

    def _rounded(self, fill: str, outline: str | None = None, radius: int = 9) -> tk.PhotoImage:
        # Ttk tiles the center of the image. Keep the tile wide enough for a full card.
        size = 2 * radius + 96
        image = tk.PhotoImage(master=self.root, width=size, height=size)
        for y in range(size):
            dy = max(radius - y, y - (size - 1 - radius), 0)
            inset = ceil(radius - sqrt(radius**2 - dy**2))
            image.put(outline or fill, to=(inset, y, size - inset, y + 1))
            if outline and 0 < y < size - 1:
                inner_dy = max(radius - y, y - (size - 1 - radius), 0)
                inner = ceil(radius - sqrt(max((radius - 1)**2 - inner_dy**2, 0)))
                if inner_dy < radius:
                    image.put(fill, to=(inner, y, size - inner, y + 1))
        self.images.append(image)
        return image

    def _surface(self, name: str, fill: str, outline: str | None = None) -> None:
        element = name + ".surface"
        self.style.element_create(element, "image", self._rounded(fill, outline, 13),
                                  border=14, padding=0, sticky="nsew", width=0, height=0)
        self.style.layout(name + ".TFrame", [(element, {"sticky": "nsew"})])
        self.style.configure(name + ".TFrame", background=BACKGROUND)

    def _button(self, name: str, default: str, hover: str, *, ink: str = INK,
                outline: str | None = None, inset: tuple[int, int] = (13, 6),
                surround: str = CARD) -> None:
        element = name + ".backing"
        self.style.element_create(
            element, "image", self._rounded(default, outline),
            ("disabled", self._rounded("#f1f4f1")),
            ("pressed", self._rounded(hover, ACCENT)),
            ("focus", self._rounded(default, ACCENT)),
            ("active", self._rounded(hover, outline)),
            border=10, padding=0, sticky="nsew", width=0, height=0,
        )
        self.style.layout(name, [(element, {
            "sticky": "nsew",
            "children": [("Button.padding", {
                "sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})],
            })],
        })])
        self.style.configure(name, background=surround, foreground=ink, padding=inset)
        self.style.map(name, background=[("disabled", surround), ("!disabled", surround)],
                       foreground=[("disabled", "#72847c"), ("!disabled", ink)])

    def _configure(self) -> None:
        style = self.style
        style.configure(".", background=BACKGROUND, font=(FONT, 10), foreground=INK)
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND, foreground=INK)
        style.configure("Card.TLabel", background=CARD)
        style.configure("Title.TLabel", font=(FONT, 23, "bold"))
        style.configure("Login.TLabel", background=CARD, font=(FONT, 26, "bold"))
        style.configure("Heading.TLabel", background=CARD, font=(FONT, 13, "bold"))
        style.configure("Value.TLabel", background=CARD, font=(FONT, 21, "bold"))
        style.configure("Hint.TLabel", background=CARD, foreground=MUTED)
        style.configure("Status.TLabel", background=BACKGROUND, foreground=MUTED)
        style.configure("HeroNote.TLabel", background=HERO, foreground=HERO_MUTED)
        style.configure("HeroValue.TLabel", background=HERO, foreground=CARD,
                        font=(FONT, 40, "bold"))
        style.configure("HeroUnit.TLabel", background=HERO, foreground=HERO_MUTED,
                        font=(FONT, 13))
        style.configure("CardBody.TFrame", background=CARD)
        style.configure("HeroBody.TFrame", background=HERO)
        self._surface("Card", CARD, LINE)
        self._surface("Hero", HERO)
        self._button("TButton", CARD, "#edf4ef", outline=LINE)
        self._button("Toolbar.TButton", CARD, "#edf4ef", outline=LINE, surround=BACKGROUND)
        self._button("Primary.TButton", ACCENT, "#287d64", ink=CARD)
        self._button("Selected.TButton", MINT, "#cee9db", ink="#164a3b")
        self._button("Nav.TButton", BACKGROUND, "#e5ede7", inset=(13, 7), surround=BACKGROUND)
        self._button("Current.Nav.TButton", MINT, "#cee9db", ink="#164a3b", inset=(13, 7),
                     surround=BACKGROUND)
        self._button("Segment.TButton", "#f0f4f1", "#e5ede7", inset=(10, 5))
        self._button("Current.Segment.TButton", "#cbe9d8", "#c1e2d0", ink="#164a3b",
                     inset=(10, 5))
        for selected in ("Current.Nav.TButton", "Current.Segment.TButton", "Selected.TButton"):
            style.configure(selected, font=(FONT, 10, "bold"))
        style.configure("TEntry", padding=(7, 5), bordercolor=LINE, lightcolor=CARD,
                        darkcolor=CARD, fieldbackground=CARD)
        style.configure("TCombobox", padding=(7, 5), bordercolor=LINE, lightcolor=CARD,
                        darkcolor=CARD, background=CARD, fieldbackground=CARD, arrowcolor=MUTED)
        style.map("TCombobox", fieldbackground=[("disabled", BACKGROUND), ("readonly", CARD)],
                  selectbackground=[("readonly", CARD)], selectforeground=[("readonly", INK)],
                  bordercolor=[("focus", ACCENT)])
        style.map("TEntry", bordercolor=[("focus", ACCENT)])
        style.configure("TNotebook", background=BACKGROUND, borderwidth=0, padding=0,
                        bordercolor=BACKGROUND, lightcolor=BACKGROUND, darkcolor=BACKGROUND)
        style.layout("TNotebook.Tab", [])
        style.configure("TableHeader.TFrame", background="#eef3ef")
        style.configure("TableHeader.TLabel", background="#eef3ef", foreground=MUTED,
                        font=(FONT, 10, "bold"))
        style.configure("Filter.Horizontal.TProgressbar", background=ACCENT, troughcolor=MINT,
                        bordercolor=MINT, lightcolor=ACCENT, darkcolor=ACCENT, thickness=6)
