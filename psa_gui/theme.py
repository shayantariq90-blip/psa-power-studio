"""Professional engineering color palette and ttk styling for PSA Power Studio."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg_main": "#0f172a",       # Deep slate navy
    "bg_panel": "#1e293b",      # Elevated slate card
    "bg_surface": "#263349",    # Table / input surface
    "bg_toolbar": "#162033",    # Top bar
    "border": "#334155",
    "text_primary": "#f8fafc",
    "text_secondary": "#94a3b8",
    "accent": "#38bdf8",        # Cyan sky
    "accent_hover": "#0ea5e9",
    "success": "#22c55e",
    "warning": "#f59e0b",
    "danger": "#ef4444",
    "slack": "#f59e0b",
    "pv": "#38bdf8",
    "pq": "#a78bfa",
    "canvas_bg": "#0b1220",
}


def apply_engineering_theme(root: tk.Tk) -> ttk.Style:
    """Apply a crisp dark-slate engineering theme across ttk widgets."""
    try:
        # Enable DPI awareness on Windows
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root.configure(bg=COLORS["bg_main"])
    style = ttk.Style(root)
    style.theme_use("clam")

    base_font = ("Segoe UI", 9)
    bold_font = ("Segoe UI", 9, "bold")
    head_font = ("Segoe UI", 10, "bold")

    style.configure(".", background=COLORS["bg_main"], foreground=COLORS["text_primary"], font=base_font)
    style.configure("TFrame", background=COLORS["bg_main"])
    style.configure("Card.TFrame", background=COLORS["bg_panel"], relief="flat")
    style.configure("Toolbar.TFrame", background=COLORS["bg_toolbar"])

    style.configure("TLabel", background=COLORS["bg_main"], foreground=COLORS["text_primary"], font=base_font)
    style.configure("Card.TLabel", background=COLORS["bg_panel"], foreground=COLORS["text_primary"], font=base_font)
    style.configure("Muted.TLabel", background=COLORS["bg_panel"], foreground=COLORS["text_secondary"], font=("Segoe UI", 8))
    style.configure("Title.TLabel", background=COLORS["bg_toolbar"], foreground=COLORS["text_primary"], font=("Segoe UI", 12, "bold"))
    style.configure("KPI.TLabel", background=COLORS["bg_panel"], foreground=COLORS["accent"], font=("Segoe UI", 13, "bold"))
    style.configure("Section.TLabel", background=COLORS["bg_panel"], foreground=COLORS["accent"], font=head_font)

    style.configure(
        "TButton",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        padding=(10, 5),
        font=bold_font,
    )
    style.map(
        "TButton",
        background=[("active", COLORS["border"]), ("pressed", COLORS["accent_hover"])],
    )

    style.configure(
        "Accent.TButton",
        background="#0284c7",
        foreground="#ffffff",
        bordercolor="#0ea5e9",
        padding=(12, 6),
        font=bold_font,
    )
    style.map(
        "Accent.TButton",
        background=[("active", "#0ea5e9"), ("pressed", "#0369a1")],
    )

    style.configure(
        "TNotebook",
        background=COLORS["bg_main"],
        bordercolor=COLORS["border"],
        tabmargins=[2, 4, 2, 0],
    )
    style.configure(
        "TNotebook.Tab",
        background=COLORS["bg_panel"],
        foreground=COLORS["text_secondary"],
        padding=(14, 7),
        font=bold_font,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["bg_surface"])],
        foreground=[("selected", COLORS["accent"])],
    )

    style.configure(
        "Treeview",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        fieldbackground=COLORS["bg_surface"],
        bordercolor=COLORS["border"],
        rowheight=24,
        font=("Consolas", 9),
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["bg_panel"],
        foreground=COLORS["accent"],
        bordercolor=COLORS["border"],
        font=bold_font,
    )
    style.map("Treeview", background=[("selected", "#0369a1")], foreground=[("selected", "#ffffff")])

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["bg_surface"],
        background=COLORS["bg_panel"],
        foreground=COLORS["text_primary"],
        arrowcolor=COLORS["accent"],
    )
    style.configure(
        "TEntry",
        fieldbackground=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        insertcolor=COLORS["text_primary"],
    )
    style.configure(
        "TSpinbox",
        fieldbackground=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
    )
    style.configure(
        "TCheckbutton",
        background=COLORS["bg_toolbar"],
        foreground=COLORS["text_primary"],
    )
    style.configure(
        "TLabelframe",
        background=COLORS["bg_panel"],
        foreground=COLORS["accent"],
        bordercolor=COLORS["border"],
    )
    style.configure(
        "TLabelframe.Label",
        background=COLORS["bg_panel"],
        foreground=COLORS["accent"],
        font=bold_font,
    )
    return style
