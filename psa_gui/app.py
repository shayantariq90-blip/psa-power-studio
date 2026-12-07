"""Main Desktop GUI Application for PSA Power Studio (3-to-30 Bus Python & ETAP Suite)."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from psa_engine.benchmarks import PRESET_LOADERS, create_3bus_research_system, generate_n_bus_system
from psa_engine.contingency import ContingencyResult, run_n_minus_1_screening
from psa_engine.etap_io import (
    export_etap_datax_bundle,
    export_ieee_cdf,
    import_etap_datax_bundle,
    load_project_json,
    save_project_json,
)
from psa_engine.models import PowerSystem
from psa_engine.power_flow import (
    PowerFlowResult,
    solve_dc_power_flow,
    solve_fast_decoupled,
    solve_gauss_seidel,
    solve_newton_raphson,
)
from psa_engine.short_circuit import FaultResult, solve_fault
from psa_gui.dialogs import BranchEditorDialog, BusEditorDialog, NBusDesignerDialog
from psa_gui.math_panel import MathInspectorPanel
from psa_gui.sld_canvas import SingleLineDiagramPanel
from psa_gui.theme import COLORS, apply_engineering_theme


class PSAPowerStudioApp:
    """Professional Power System Analysis & 3-to-30 Bus Designer Workstation."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PSA Power Studio — 3-to-30 Bus Python & ETAP Research Suite")
        self.root.geometry("1460x880")
        self.root.minsize(1160, 720)
        apply_engineering_theme(self.root)

        self.system: PowerSystem = create_3bus_research_system()
        self.pf_result: PowerFlowResult | None = None
        self.fault_result: FaultResult | None = None
        self.contingency_result: ContingencyResult | None = None

        self._build_menu()
        self._build_toolbar()
        self._build_kpi_bar()
        self._build_main_workspace()
        self._build_statusbar()

        self.refresh_network_tables()
        self.run_power_flow()

    # ------------------------------------------------------------------ UI Layout
    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root, bg=COLORS["bg_panel"], fg=COLORS["text_primary"])
        file_menu = tk.Menu(menubar, tearoff=0, bg=COLORS["bg_panel"], fg=COLORS["text_primary"])
        file_menu.add_command(label="New 3-to-30 Bus Design...", command=self.open_nbus_designer)
        file_menu.add_separator()
        file_menu.add_command(label="Open JSON Project...", command=self.open_json_project)
        file_menu.add_command(label="Save JSON Project...", command=self.save_json_project)
        file_menu.add_separator()
        file_menu.add_command(label="Export ETAP DataX CSV Bundle...", command=self.export_etap_bundle)
        file_menu.add_command(label="Import ETAP DataX CSV Bundle...", command=self.import_etap_bundle)
        file_menu.add_command(label="Export IEEE Common Data Format (.cdf)...", command=self.export_cdf)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menubar.add_cascade(label="File & ETAP", menu=file_menu)

        study_menu = tk.Menu(menubar, tearoff=0, bg=COLORS["bg_panel"], fg=COLORS["text_primary"])
        study_menu.add_command(label="Run Power Flow (F5)", command=self.run_power_flow)
        study_menu.add_command(label="Run Short-Circuit Analysis", command=self.run_fault_study)
        study_menu.add_command(label="Run N-1 Contingency Screening", command=self.run_contingency_study)
        menubar.add_cascade(label="Studies", menu=study_menu)

        self.root.config(menu=menubar)
        self.root.bind("<F5>", lambda _e: self.run_power_flow())

    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self.root, style="Toolbar.TFrame", padding=(12, 8))
        bar.pack(fill="x")

        ttk.Label(bar, text="PSA Power Studio", style="Title.TLabel").pack(side="left", padx=(0, 14))

        ttk.Label(bar, text="Preset:", style="Card.TLabel", background=COLORS["bg_toolbar"]).pack(side="left", padx=(0, 4))
        self.preset_var = tk.StringVar(value="3-Bus Research & ETAP Benchmark")
        preset_cb = ttk.Combobox(
            bar,
            textvariable=self.preset_var,
            values=list(PRESET_LOADERS.keys()),
            state="readonly",
            width=30,
        )
        preset_cb.pack(side="left", padx=(0, 6))
        preset_cb.bind("<<ComboboxSelected>>", self._on_preset_selected)

        ttk.Button(bar, text="Design 3-30 Bus...", command=self.open_nbus_designer).pack(side="left", padx=4)

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=10)

        ttk.Label(bar, text="Solver:", style="Card.TLabel", background=COLORS["bg_toolbar"]).pack(side="left", padx=(0, 4))
        self.solver_var = tk.StringVar(value="Newton-Raphson (Polar)")
        ttk.Combobox(
            bar,
            textvariable=self.solver_var,
            values=[
                "Newton-Raphson (Polar)",
                "Gauss-Seidel",
                "Fast Decoupled (XB)",
                "DC Power Flow",
            ],
            state="readonly",
            width=22,
        ).pack(side="left", padx=(0, 6))

        self.flat_start_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Flat Start", variable=self.flat_start_var).pack(side="left", padx=4)

        self.q_limit_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Enforce PV Q-Limits", variable=self.q_limit_var).pack(side="left", padx=4)

        ttk.Button(bar, text="Run Power Flow", style="Accent.TButton", command=self.run_power_flow).pack(
            side="left", padx=(8, 4)
        )
        ttk.Button(bar, text="Export ETAP CSV", command=self.export_etap_bundle).pack(side="right", padx=4)

    def _build_kpi_bar(self) -> None:
        kpi_wrap = ttk.Frame(self.root, padding=(10, 6, 10, 4))
        kpi_wrap.pack(fill="x")
        self.kpi_vars: dict[str, tk.StringVar] = {}
        cards = [
            ("Network Size", "size", "3 Buses / 3 Branches"),
            ("Total Generation", "gen", "0.00 MW / 0.00 MVAR"),
            ("Total Load", "load", "0.00 MW / 0.00 MVAR"),
            ("System Losses", "loss", "0.000 MW / 0.000 MVAR"),
            ("Voltage Range", "vrange", "1.000 - 1.050 pu"),
            ("Solver Status", "status", "Ready"),
        ]
        for idx, (title, key, default) in enumerate(cards):
            card = ttk.Frame(kpi_wrap, style="Card.TFrame", padding=(10, 6))
            card.grid(row=0, column=idx, sticky="nsew", padx=4)
            kpi_wrap.columnconfigure(idx, weight=1)
            ttk.Label(card, text=title, style="Muted.TLabel").pack(anchor="w")
            var = tk.StringVar(value=default)
            self.kpi_vars[key] = var
            ttk.Label(card, textvariable=var, style="KPI.TLabel").pack(anchor="w")

    def _build_main_workspace(self) -> None:
        paned = ttk.PanedWindow(self.root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=10, pady=(2, 6))

        # Left Pane: Network Component Tables (Buses & Branches)
        left = ttk.Frame(paned, style="Card.TFrame", padding=8)
        paned.add(left, weight=2)

        # Buses header + buttons
        bh = ttk.Frame(left, style="Card.TFrame")
        bh.pack(fill="x", pady=(0, 4))
        ttk.Label(bh, text="Buses (3-30 Designer)", style="Section.TLabel").pack(side="left")
        ttk.Button(bh, text="- Del", width=5, command=self.delete_selected_bus).pack(side="right", padx=2)
        ttk.Button(bh, text="Edit", width=5, command=self.edit_selected_bus).pack(side="right", padx=2)
        ttk.Button(bh, text="+ Bus", width=6, command=self.add_bus).pack(side="right", padx=2)

        bus_cols = ("ID", "Type", "kV", "V_pu", "Pgen", "Pload", "Qload")
        self.bus_tree = ttk.Treeview(left, columns=bus_cols, show="headings", height=10)
        for col, w in [("ID", 36), ("Type", 48), ("kV", 52), ("V_pu", 55), ("Pgen", 58), ("Pload", 58), ("Qload", 58)]:
            self.bus_tree.heading(col, text=col)
            self.bus_tree.column(col, width=w, anchor="center")
        self.bus_tree.pack(fill="both", expand=True, pady=(0, 8))
        self.bus_tree.bind("<Double-1>", lambda _e: self.edit_selected_bus())

        # Branches header + buttons
        brh = ttk.Frame(left, style="Card.TFrame")
        brh.pack(fill="x", pady=(4, 4))
        ttk.Label(brh, text="Branches (Lines & Transformers)", style="Section.TLabel").pack(side="left")
        ttk.Button(brh, text="- Del", width=5, command=self.delete_selected_branch).pack(side="right", padx=2)
        ttk.Button(brh, text="Edit", width=5, command=self.edit_selected_branch).pack(side="right", padx=2)
        ttk.Button(brh, text="+ Branch", width=8, command=self.add_branch).pack(side="right", padx=2)

        br_cols = ("ID", "Type", "From-To", "R_pu", "X_pu", "B_pu", "Tap")
        self.branch_tree = ttk.Treeview(left, columns=br_cols, show="headings", height=10)
        for col, w in [("ID", 36), ("Type", 66), ("From-To", 64), ("R_pu", 56), ("X_pu", 56), ("B_pu", 54), ("Tap", 48)]:
            self.branch_tree.heading(col, text=col)
            self.branch_tree.column(col, width=w, anchor="center")
        self.branch_tree.pack(fill="both", expand=True)
        self.branch_tree.bind("<Double-1>", lambda _e: self.edit_selected_branch())

        # Right Pane: Multi-Tab Analysis Workspace
        right = ttk.Frame(paned)
        paned.add(right, weight=5)
        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: Single-Line Diagram
        self.sld_panel = SingleLineDiagramPanel(self.notebook, on_bus_double_click=self.edit_bus_by_id)
        self.notebook.add(self.sld_panel, text="Single-Line Diagram")

        # Tab 2: Power Flow Results & Plots
        self._build_power_flow_tab()

        # Tab 3: Mathematical Elaboration & Matrix Inspector
        self.math_panel = MathInspectorPanel(self.notebook)
        self.notebook.add(self.math_panel, text="Mathematical Formulation & Matrices")

        # Tab 4: Short-Circuit Analysis
        self._build_short_circuit_tab()

        # Tab 5: N-1 Contingency & ETAP Physical Bridge
        self._build_contingency_etap_tab()

    def _build_power_flow_tab(self) -> None:
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=8)
        self.notebook.add(tab, text="Power Flow Results & Plots")

        paned = ttk.PanedWindow(tab, orient="vertical")
        paned.pack(fill="both", expand=True)

        tables_frame = ttk.Frame(paned, style="Card.TFrame")
        plots_frame = ttk.Frame(paned, style="Card.TFrame")
        paned.add(tables_frame, weight=3)
        paned.add(plots_frame, weight=2)

        sub_nb = ttk.Notebook(tables_frame)
        sub_nb.pack(fill="both", expand=True)

        # Bus results table
        bus_tab = ttk.Frame(sub_nb, style="Card.TFrame")
        sub_nb.add(bus_tab, text="Bus Voltage & Generation Results")
        pf_bus_cols = (
            "Bus ID", "Name", "Type", "Base kV", "V (pu)", "V (kV)",
            "Angle (deg)", "P Gen (MW)", "Q Gen (MVAR)", "P Load (MW)", "Q Load (MVAR)", "Status"
        )
        self.pf_bus_tree = ttk.Treeview(bus_tab, columns=pf_bus_cols, show="headings")
        for c in pf_bus_cols:
            self.pf_bus_tree.heading(c, text=c)
            self.pf_bus_tree.column(c, width=82 if c != "Name" else 130, anchor="center")
        self.pf_bus_tree.pack(fill="both", expand=True)

        # Branch results table
        br_tab = ttk.Frame(sub_nb, style="Card.TFrame")
        sub_nb.add(br_tab, text="Branch Power Flows & Losses")
        pf_br_cols = (
            "Branch ID", "Name", "From", "To", "P From (MW)", "Q From (MVAR)",
            "P To (MW)", "Q To (MVAR)", "P Loss (MW)", "S Flow (MVA)", "Loading (%)", "Status"
        )
        self.pf_br_tree = ttk.Treeview(br_tab, columns=pf_br_cols, show="headings")
        for c in pf_br_cols:
            self.pf_br_tree.heading(c, text=c)
            self.pf_br_tree.column(c, width=82 if c != "Name" else 120, anchor="center")
        self.pf_br_tree.pack(fill="both", expand=True)

        # Dual Matplotlib plots
        self.pf_fig = Figure(figsize=(9.0, 2.8), dpi=100, facecolor=COLORS["bg_panel"])
        self.ax_volt = self.pf_fig.add_subplot(121)
        self.ax_conv = self.pf_fig.add_subplot(122)
        self.pf_canvas = FigureCanvasTkAgg(self.pf_fig, master=plots_frame)
        self.pf_canvas.get_tk_widget().pack(fill="both", expand=True)

    def _build_short_circuit_tab(self) -> None:
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=10)
        self.notebook.add(tab, text="Short-Circuit (Fault Analysis)")

        ctrl = ttk.Frame(tab, style="Card.TFrame", padding=(0, 0, 0, 8))
        ctrl.pack(fill="x")

        ttk.Label(ctrl, text="Faulted Bus:", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self.sc_bus_var = tk.IntVar(value=3)
        self.sc_bus_cb = ttk.Combobox(ctrl, textvariable=self.sc_bus_var, state="readonly", width=10)
        self.sc_bus_cb.pack(side="left", padx=(0, 12))

        ttk.Label(ctrl, text="Fault Type:", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self.sc_type_var = tk.StringVar(value="3P")
        ttk.Combobox(
            ctrl,
            textvariable=self.sc_type_var,
            values=["3P", "SLG", "LL", "DLG"],
            state="readonly",
            width=8,
        ).pack(side="left", padx=(0, 12))

        ttk.Label(ctrl, text="Rf (pu):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self.sc_rf_var = tk.StringVar(value="0.0")
        ttk.Entry(ctrl, textvariable=self.sc_rf_var, width=7).pack(side="left", padx=(0, 10))

        ttk.Label(ctrl, text="Xf (pu):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self.sc_xf_var = tk.StringVar(value="0.0")
        ttk.Entry(ctrl, textvariable=self.sc_xf_var, width=7).pack(side="left", padx=(0, 12))

        ttk.Button(ctrl, text="Run Fault Study", style="Accent.TButton", command=self.run_fault_study).pack(side="left")

        self.sc_summary_lbl = ttk.Label(tab, text="Select fault parameters and click Run Fault Study.", style="Section.TLabel")
        self.sc_summary_lbl.pack(anchor="w", pady=(2, 8))

        body = ttk.PanedWindow(tab, orient="horizontal")
        body.pack(fill="both", expand=True)

        left = ttk.Frame(body, style="Card.TFrame")
        right = ttk.Frame(body, style="Card.TFrame")
        body.add(left, weight=3)
        body.add(right, weight=2)

        sc_cols = ("Bus ID", "Name", "Base kV", "|Va| (pu)", "|Vb| (pu)", "|Vc| (pu)", "|V1| (pu)", "|V2| (pu)", "|V0| (pu)")
        self.sc_bus_tree = ttk.Treeview(left, columns=sc_cols, show="headings", height=10)
        for c in sc_cols:
            self.sc_bus_tree.heading(c, text=c)
            self.sc_bus_tree.column(c, width=72 if c != "Name" else 115, anchor="center")
        self.sc_bus_tree.pack(fill="both", expand=True, pady=(0, 8))

        br_cols = ("Branch ID", "From -> To", "|Ia| (pu)", "|Ib| (pu)", "|Ic| (pu)", "|I_max| (kA)")
        self.sc_br_tree = ttk.Treeview(left, columns=br_cols, show="headings", height=8)
        for c in br_cols:
            self.sc_br_tree.heading(c, text=c)
            self.sc_br_tree.column(c, width=90, anchor="center")
        self.sc_br_tree.pack(fill="both", expand=True)

        self.sc_fig = Figure(figsize=(4.8, 4.4), dpi=100, facecolor=COLORS["bg_panel"])
        self.sc_ax = self.sc_fig.add_subplot(111)
        self.sc_canvas = FigureCanvasTkAgg(self.sc_fig, master=right)
        self.sc_canvas.get_tk_widget().pack(fill="both", expand=True)

    def _build_contingency_etap_tab(self) -> None:
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=10)
        self.notebook.add(tab, text="N-1 Contingency & ETAP Bridge")

        ctrl = ttk.Frame(tab, style="Card.TFrame", padding=(0, 0, 0, 8))
        ctrl.pack(fill="x")
        ttk.Button(
            ctrl,
            text="Run Full AC N-1 Contingency Screening",
            style="Accent.TButton",
            command=self.run_contingency_study,
        ).pack(side="left", padx=(0, 10))
        ttk.Button(ctrl, text="Export ETAP DataX CSV Bundle", command=self.export_etap_bundle).pack(side="left", padx=4)
        ttk.Button(ctrl, text="Export IEEE CDF (.cdf)", command=self.export_cdf).pack(side="left", padx=4)

        self.cont_summary_lbl = ttk.Label(
            tab,
            text="Click 'Run Full AC N-1 Contingency Screening' to evaluate single-branch outages.",
            style="Muted.TLabel",
        )
        self.cont_summary_lbl.pack(anchor="w", pady=(0, 6))

        paned = ttk.PanedWindow(tab, orient="vertical")
        paned.pack(fill="both", expand=True)

        top = ttk.Frame(paned, style="Card.TFrame")
        bot = ttk.Frame(paned, style="Card.TFrame")
        paned.add(top, weight=3)
        paned.add(bot, weight=2)

        cont_cols = ("Contingency", "Converged", "Min V (pu)", "Max V (pu)", "Max Loading (%)", "Loss (MW)", "Status")
        self.cont_tree = ttk.Treeview(top, columns=cont_cols, show="headings", height=9)
        for c in cont_cols:
            self.cont_tree.heading(c, text=c)
            self.cont_tree.column(c, width=110 if c != "Contingency" else 180, anchor="center")
        self.cont_tree.pack(fill="both", expand=True)

        ttk.Label(
            bot,
            text="ETAP Physical Parameters Preview (Z_base = kV^2 / MVA_base -> Ohms, Amps, X/R Ratio):",
            style="Section.TLabel",
        ).pack(anchor="w", pady=(4, 4))
        etap_cols = ("Element", "From-To", "kV", "R (Ohm)", "X (Ohm)", "X/R", "Rating (MVA)", "Ampacity (A)")
        self.etap_tree = ttk.Treeview(bot, columns=etap_cols, show="headings", height=6)
        for c in etap_cols:
            self.etap_tree.heading(c, text=c)
            self.etap_tree.column(c, width=96 if c != "Element" else 135, anchor="center")
        self.etap_tree.pack(fill="both", expand=True)

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar(value="Ready.")
        bar = ttk.Label(
            self.root,
            textvariable=self.status_var,
            relief="sunken",
            anchor="w",
            padding=(10, 4),
        )
        bar.pack(fill="x", side="bottom")

    # ------------------------------------------------------------------ Actions
    def _on_preset_selected(self, _event=None) -> None:
        key = self.preset_var.get()
        loader = PRESET_LOADERS.get(key)
        if loader:
            self.system = loader()
            self.fault_result = None
            self.contingency_result = None
            self.refresh_network_tables()
            self.run_power_flow()

    def open_nbus_designer(self) -> None:
        dlg = NBusDesignerDialog(self.root, current_n=len(self.system.buses))
        self.root.wait_window(dlg)
        if dlg.result:
            self.system = generate_n_bus_system(**dlg.result)
            self.fault_result = None
            self.contingency_result = None
            self.refresh_network_tables()
            self.run_power_flow()
            self.status_var.set(f"Generated {self.system.name}.")

    def refresh_network_tables(self) -> None:
        for item in self.bus_tree.get_children():
            self.bus_tree.delete(item)
        for b in self.system.sorted_buses():
            self.bus_tree.insert(
                "",
                "end",
                iid=str(b.bus_id),
                values=(b.bus_id, b.bus_type, f"{b.base_kv:.1f}", f"{b.vm_pu:.3f}", f"{b.p_gen_mw:.1f}", f"{b.p_load_mw:.1f}", f"{b.q_load_mvar:.1f}"),
            )

        for item in self.branch_tree.get_children():
            self.branch_tree.delete(item)
        for br in self.system.branches:
            self.branch_tree.insert(
                "",
                "end",
                iid=str(br.branch_id),
                values=(
                    br.branch_id,
                    br.branch_type[:5],
                    f"{br.from_bus}-{br.to_bus}",
                    f"{br.r_pu:.4f}",
                    f"{br.x_pu:.4f}",
                    f"{br.b_total_pu:.4f}",
                    f"{br.tap_ratio:.3f}",
                ),
            )

        bus_ids = [b.bus_id for b in self.system.sorted_buses()]
        self.sc_bus_cb["values"] = bus_ids
        if bus_ids and self.sc_bus_var.get() not in bus_ids:
            self.sc_bus_var.set(bus_ids[-1])

        self._refresh_etap_preview_table()
        self.kpi_vars["size"].set(f"{len(self.system.buses)} Buses / {len(self.system.branches)} Branches")

    def _refresh_etap_preview_table(self) -> None:
        for item in self.etap_tree.get_children():
            self.etap_tree.delete(item)
        bus_map = {b.bus_id: b for b in self.system.buses}
        for br in self.system.branches:
            fb = bus_map[br.from_bus]
            z_base = (fb.base_kv ** 2) / self.system.base_mva
            r_ohm = br.r_pu * z_base
            x_ohm = br.x_pu * z_base
            xr = (br.x_pu / br.r_pu) if abs(br.r_pu) > 1e-9 else 999.0
            amp = (br.rate_a_mva * 1000.0) / (np.sqrt(3.0) * fb.base_kv)
            self.etap_tree.insert(
                "",
                "end",
                values=(
                    br.name or f"{br.branch_type} {br.from_bus}-{br.to_bus}",
                    f"{br.from_bus}-{br.to_bus}",
                    f"{fb.base_kv:.1f}",
                    f"{r_ohm:.3f}",
                    f"{x_ohm:.3f}",
                    f"{xr:.2f}",
                    f"{br.rate_a_mva:.1f}",
                    f"{amp:.1f}",
                ),
            )

    def add_bus(self) -> None:
        if len(self.system.buses) >= 30:
            messagebox.showwarning("Bus Limit", "This 3-to-30 bus designer supports up to 30 buses.")
            return
        next_id = max((b.bus_id for b in self.system.buses), default=0) + 1
        dlg = BusEditorDialog(self.root, bus=None, next_id=next_id)
        self.root.wait_window(dlg)
        if dlg.result:
            # Place near center for immediate SLD visibility
            dlg.result.x_pos = 50.0
            dlg.result.y_pos = 50.0
            self.system.buses.append(dlg.result)
            self.refresh_network_tables()
            self.sld_panel.set_data(self.system, self.pf_result, self.fault_result)
            self.status_var.set(f"Added Bus {dlg.result.bus_id}. Connect a branch before solving.")

    def edit_selected_bus(self) -> None:
        sel = self.bus_tree.selection()
        if not sel:
            messagebox.showinfo("Select Bus", "Please select a bus row to edit.")
            return
        self.edit_bus_by_id(int(sel[0]))

    def edit_bus_by_id(self, bus_id: int) -> None:
        bus = self.system.get_bus(bus_id)
        dlg = BusEditorDialog(self.root, bus=bus)
        self.root.wait_window(dlg)
        if dlg.result:
            for idx, b in enumerate(self.system.buses):
                if b.bus_id == bus_id:
                    self.system.buses[idx] = dlg.result
                    break
            self.refresh_network_tables()
            self.run_power_flow()

    def delete_selected_bus(self) -> None:
        if len(self.system.buses) <= 3:
            messagebox.showwarning("Minimum Buses", "A minimum of 3 buses is required.")
            return
        sel = self.bus_tree.selection()
        if not sel:
            return
        bid = int(sel[0])
        bus = self.system.get_bus(bid)
        if bus.bus_type == "Slack":
            messagebox.showwarning("Slack Bus", "Cannot delete the Slack (Swing) bus.")
            return
        self.system.buses = [b for b in self.system.buses if b.bus_id != bid]
        self.system.branches = [br for br in self.system.branches if br.from_bus != bid and br.to_bus != bid]
        self.refresh_network_tables()
        if not self.system.validate():
            self.run_power_flow()
        else:
            self.sld_panel.set_data(self.system, None, None)

    def add_branch(self) -> None:
        bus_ids = [b.bus_id for b in self.system.sorted_buses()]
        next_id = max((br.branch_id for br in self.system.branches), default=0) + 1
        dlg = BranchEditorDialog(self.root, bus_ids=bus_ids, branch=None, next_id=next_id)
        self.root.wait_window(dlg)
        if dlg.result:
            self.system.branches.append(dlg.result)
            self.refresh_network_tables()
            if not self.system.validate():
                self.run_power_flow()
            else:
                self.sld_panel.set_data(self.system, self.pf_result, self.fault_result)

    def edit_selected_branch(self) -> None:
        sel = self.branch_tree.selection()
        if not sel:
            messagebox.showinfo("Select Branch", "Please select a branch row to edit.")
            return
        brid = int(sel[0])
        branch = next(br for br in self.system.branches if br.branch_id == brid)
        bus_ids = [b.bus_id for b in self.system.sorted_buses()]
        dlg = BranchEditorDialog(self.root, bus_ids=bus_ids, branch=branch)
        self.root.wait_window(dlg)
        if dlg.result:
            for idx, br in enumerate(self.system.branches):
                if br.branch_id == brid:
                    self.system.branches[idx] = dlg.result
                    break
            self.refresh_network_tables()
            self.run_power_flow()

    def delete_selected_branch(self) -> None:
        sel = self.branch_tree.selection()
        if not sel:
            return
        brid = int(sel[0])
        self.system.branches = [br for br in self.system.branches if br.branch_id != brid]
        self.refresh_network_tables()
        if not self.system.validate():
            self.run_power_flow()
        else:
            self.sld_panel.set_data(self.system, None, None)

    def run_power_flow(self) -> None:
        errors = self.system.validate()
        if errors:
            messagebox.showerror("Topology / Data Validation Error", "\n".join(errors))
            self.status_var.set("Validation failed: " + errors[0])
            return

        solver = self.solver_var.get()
        flat = bool(self.flat_start_var.get())
        qlim = bool(self.q_limit_var.get())

        try:
            if solver == "Newton-Raphson (Polar)":
                res = solve_newton_raphson(self.system, flat_start=flat, enforce_q_limits=qlim)
            elif solver == "Gauss-Seidel":
                res = solve_gauss_seidel(self.system, flat_start=flat)
            elif solver == "Fast Decoupled (XB)":
                res = solve_fast_decoupled(self.system, flat_start=flat)
            else:
                res = solve_dc_power_flow(self.system)
        except Exception as exc:
            messagebox.showerror("Solver Error", str(exc))
            return

        self.pf_result = res
        self._update_pf_views(res)
        self.sld_panel.set_data(self.system, res, self.fault_result)
        self.math_panel.update_view(self.system, res)
        self.status_var.set(
            f"{res.method} | Converged={res.converged} in {res.iterations} iter ({res.elapsed_ms:.2f} ms) | Max mismatch={res.max_mismatch_pu:.2e} pu"
        )

    def _update_pf_views(self, res: PowerFlowResult) -> None:
        self.kpi_vars["gen"].set(f"{res.total_gen_mw:.2f} MW / {res.total_gen_mvar:.2f} MVAR")
        self.kpi_vars["load"].set(f"{res.total_load_mw:.2f} MW / {res.total_load_mvar:.2f} MVAR")
        self.kpi_vars["loss"].set(f"{res.total_loss_mw:.3f} MW / {res.total_loss_mvar:.3f} MVAR")
        v_min = float(res.bus_results["V (pu)"].min())
        v_max = float(res.bus_results["V (pu)"].max())
        self.kpi_vars["vrange"].set(f"{v_min:.4f} - {v_max:.4f} pu")
        self.kpi_vars["status"].set(
            f"{'Converged' if res.converged else 'Diverged'} ({res.iterations} it, {res.elapsed_ms:.1f} ms)"
        )

        for item in self.pf_bus_tree.get_children():
            self.pf_bus_tree.delete(item)
        for _, r in res.bus_results.iterrows():
            self.pf_bus_tree.insert(
                "",
                "end",
                values=(
                    int(r["Bus ID"]), r["Name"], r["Type"], f"{r['Base kV']:.1f}",
                    f"{r['V (pu)']:.5f}", f"{r['V (kV)']:.3f}", f"{r['Angle (deg)']:.3f}",
                    f"{r['P Gen (MW)']:.3f}", f"{r['Q Gen (MVAR)']:.3f}",
                    f"{r['P Load (MW)']:.2f}", f"{r['Q Load (MVAR)']:.2f}", r["Status"],
                ),
            )

        for item in self.pf_br_tree.get_children():
            self.pf_br_tree.delete(item)
        for _, r in res.branch_results.iterrows():
            self.pf_br_tree.insert(
                "",
                "end",
                values=(
                    int(r["Branch ID"]), r["Name"], int(r["From"]), int(r["To"]),
                    f"{r['P From (MW)']:.3f}", f"{r['Q From (MVAR)']:.3f}",
                    f"{r['P To (MW)']:.3f}", f"{r['Q To (MVAR)']:.3f}",
                    f"{r['P Loss (MW)']:.4f}", f"{r['S Flow (MVA)']:.3f}",
                    f"{r['Loading (%)']:.2f}%", r["Status"],
                ),
            )

        # Plot Voltage Profile and Convergence Trace
        self.ax_volt.clear()
        self.ax_conv.clear()
        for ax in (self.ax_volt, self.ax_conv):
            ax.set_facecolor(COLORS["bg_surface"])
            ax.tick_params(colors=COLORS["text_secondary"], labelsize=8)
            for sp in ax.spines.values():
                sp.set_edgecolor(COLORS["border"])

        bus_ids = res.bus_results["Bus ID"].tolist()
        vm = res.bus_results["V (pu)"].tolist()
        bar_colors = [
            COLORS["danger"] if (v < 0.95 or v > 1.05) else COLORS["accent"]
            for v in vm
        ]
        self.ax_volt.bar([str(b) for b in bus_ids], vm, color=bar_colors, edgecolor="#0f172a")
        self.ax_volt.axhline(1.05, color=COLORS["warning"], linestyle="--", lw=1.0, label="1.05 pu")
        self.ax_volt.axhline(0.95, color=COLORS["danger"], linestyle="--", lw=1.0, label="0.95 pu")
        self.ax_volt.set_ylim(max(0.75, min(vm) - 0.05), min(1.15, max(vm) + 0.04))
        self.ax_volt.set_title("Bus Voltage Profile (pu)", color=COLORS["text_primary"], fontsize=9.5, fontweight="bold")
        self.ax_volt.set_xlabel("Bus ID", color=COLORS["text_secondary"], fontsize=8)
        self.ax_volt.legend(fontsize=7.5, loc="lower right")

        iters = [rec.iteration for rec in res.iteration_history]
        mism = [max(rec.max_mismatch_pu, 1e-14) for rec in res.iteration_history]
        self.ax_conv.semilogy(iters, mism, marker="o", color=COLORS["success"], lw=1.8, markersize=4)
        self.ax_conv.set_title(f"Convergence Trace ({res.method})", color=COLORS["text_primary"], fontsize=9.5, fontweight="bold")
        self.ax_conv.set_xlabel("Iteration", color=COLORS["text_secondary"], fontsize=8)
        self.ax_conv.set_ylabel("Max Mismatch (pu)", color=COLORS["text_secondary"], fontsize=8)
        self.ax_conv.grid(True, which="both", color=COLORS["border"], alpha=0.45, linestyle=":")

        self.pf_fig.tight_layout(pad=1.0)
        self.pf_canvas.draw_idle()

    def run_fault_study(self) -> None:
        try:
            f_bus = int(self.sc_bus_var.get())
            f_type = self.sc_type_var.get()
            rf = float(self.sc_rf_var.get())
            xf = float(self.sc_xf_var.get())
        except Exception as exc:
            messagebox.showerror("Invalid Fault Input", str(exc))
            return

        prefault = None
        if self.pf_result is not None and len(self.pf_result.bus_results) == len(self.system.buses):
            vm = self.pf_result.bus_results["V (pu)"].to_numpy()
            va = np.deg2rad(self.pf_result.bus_results["Angle (deg)"].to_numpy())
            prefault = vm * np.exp(1j * va)

        try:
            sc = solve_fault(
                self.system,
                fault_bus_id=f_bus,
                fault_type=f_type,  # type: ignore[arg-type]
                z_fault_pu=complex(rf, xf),
                prefault_voltages=prefault,
            )
        except Exception as exc:
            messagebox.showerror("Short-Circuit Error", str(exc))
            return

        self.fault_result = sc
        self.sc_summary_lbl.configure(
            text=(
                f"Fault @ Bus {sc.fault_bus_id} ({sc.fault_type}):  "
                f"I_max = {sc.i_fault_max_ka:.3f} kA ({sc.i_fault_max_pu:.3f} pu)  |  "
                f"Fault MVA = {sc.fault_mva:.2f} MVA  |  "
                f"Z1 = {sc.z1_thevenin.real:.4f}{sc.z1_thevenin.imag:+.4f}j pu, "
                f"Z0 = {sc.z0_thevenin.real:.4f}{sc.z0_thevenin.imag:+.4f}j pu"
            )
        )

        for item in self.sc_bus_tree.get_children():
            self.sc_bus_tree.delete(item)
        for _, r in sc.bus_voltages_df.iterrows():
            self.sc_bus_tree.insert("", "end", values=tuple(r.values))

        for item in self.sc_br_tree.get_children():
            self.sc_br_tree.delete(item)
        for _, r in sc.branch_contributions_df.iterrows():
            self.sc_br_tree.insert("", "end", values=tuple(r.values))

        self.sc_ax.clear()
        self.sc_ax.set_facecolor(COLORS["bg_surface"])
        bids = sc.bus_voltages_df["Bus ID"].astype(str).tolist()
        x = np.arange(len(bids))
        w = 0.26
        self.sc_ax.bar(x - w, sc.bus_voltages_df["|Va| (pu)"], width=w, label="|Va|", color="#ef4444")
        self.sc_ax.bar(x, sc.bus_voltages_df["|Vb| (pu)"], width=w, label="|Vb|", color="#f59e0b")
        self.sc_ax.bar(x + w, sc.bus_voltages_df["|Vc| (pu)"], width=w, label="|Vc|", color="#38bdf8")
        self.sc_ax.set_xticks(x)
        self.sc_ax.set_xticklabels(bids)
        self.sc_ax.set_title(f"Post-Fault Phase Voltages ({sc.fault_type} @ Bus {f_bus})", color=COLORS["text_primary"], fontsize=9.5, fontweight="bold")
        self.sc_ax.set_ylabel("Voltage (pu)", color=COLORS["text_secondary"], fontsize=8)
        self.sc_ax.tick_params(colors=COLORS["text_secondary"], labelsize=7.5)
        self.sc_ax.legend(fontsize=8)
        self.sc_fig.tight_layout(pad=0.8)
        self.sc_canvas.draw_idle()

        self.sld_panel.set_data(self.system, self.pf_result, sc)
        self.notebook.select(3)
        self.status_var.set(f"Short-circuit {f_type} at Bus {f_bus}: {sc.i_fault_max_ka:.3f} kA ({sc.fault_mva:.1f} MVA).")

    def run_contingency_study(self) -> None:
        try:
            cres = run_n_minus_1_screening(self.system)
        except Exception as exc:
            messagebox.showerror("Contingency Error", str(exc))
            return

        self.contingency_result = cres
        self.cont_summary_lbl.configure(
            text=(
                f"Screened {cres.total_contingencies} N-1 branch outages: "
                f"{cres.secure_count} Secure, {cres.violation_count} Violations, "
                f"{cres.non_converged_count} Islanded/Non-Converged."
            )
        )
        for item in self.cont_tree.get_children():
            self.cont_tree.delete(item)
        for _, r in cres.summary_df.iterrows():
            self.cont_tree.insert("", "end", values=tuple("" if pd_na(v) else v for v in r.values))

        self.notebook.select(4)
        self.status_var.set(
            f"N-1 Screening complete: {cres.secure_count}/{cres.total_contingencies} secure contingencies."
        )

    # ------------------------------------------------------------------ File / ETAP I/O
    def export_etap_bundle(self) -> None:
        folder = filedialog.askdirectory(title="Select Folder for ETAP DataX CSV Bundle")
        if not folder:
            return
        files = export_etap_datax_bundle(self.system, folder)
        messagebox.showinfo(
            "ETAP DataX Export Complete",
            f"Exported {len(files)} ETAP-compatible CSV files to:\n{folder}",
        )
        self.status_var.set(f"Exported ETAP DataX bundle to {folder}.")

    def import_etap_bundle(self) -> None:
        folder = filedialog.askdirectory(title="Select ETAP DataX CSV Bundle Folder")
        if not folder:
            return
        try:
            self.system = import_etap_datax_bundle(folder)
            self.fault_result = None
            self.contingency_result = None
            self.refresh_network_tables()
            self.run_power_flow()
            self.status_var.set(f"Imported ETAP bundle: {self.system.name}.")
        except Exception as exc:
            messagebox.showerror("ETAP Import Failed", str(exc))

    def export_cdf(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Export IEEE Common Data Format (.cdf)",
            defaultextension=".cdf",
            initialfile=f"{self.system.name.replace(' ', '_')}.cdf",
            filetypes=[("IEEE CDF", "*.cdf"), ("Text File", "*.txt")],
        )
        if not path:
            return
        export_ieee_cdf(self.system, path)
        messagebox.showinfo("IEEE CDF Exported", f"Saved IEEE CDF file to:\n{path}")

    def save_json_project(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save PSA Project JSON",
            defaultextension=".json",
            initialfile=f"{self.system.name.replace(' ', '_')}.json",
            filetypes=[("PSA Project JSON", "*.json")],
        )
        if not path:
            return
        save_project_json(self.system, path)
        self.status_var.set(f"Saved project to {path}.")

    def open_json_project(self) -> None:
        path = filedialog.askopenfilename(
            title="Open PSA Project JSON",
            filetypes=[("PSA Project JSON", "*.json")],
        )
        if not path:
            return
        try:
            self.system = load_project_json(path)
            self.fault_result = None
            self.contingency_result = None
            self.refresh_network_tables()
            self.run_power_flow()
            self.status_var.set(f"Loaded project {self.system.name}.")
        except Exception as exc:
            messagebox.showerror("Open Project Failed", str(exc))


def pd_na(val) -> bool:
    try:
        import math
        return val is None or (isinstance(val, float) and math.isnan(val))
    except Exception:
        return False


def launch_gui() -> None:
    root = tk.Tk()
    PSAPowerStudioApp(root)
    root.mainloop()
