"""Interactive Mathematical Elaboration & Matrix Inspector panel."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from psa_engine.models import PowerSystem
from psa_engine.power_flow import PowerFlowResult
from psa_engine.ybus import build_ybus
from psa_gui.theme import COLORS


MATHEMATICAL_SUMMARY = """
====================================================================================
   POWER SYSTEM ANALYSIS (PSA) - RESEARCHER MATHEMATICAL FORMULATION
====================================================================================

1. PER-UNIT (PU) SYSTEM & BASE CONVERSIONS (ETAP <-> PYTHON EQUIVALENCE)
   Let S_base (MVA) be the 3-phase system power base and V_base (kV, L-L) be the bus voltage base:
       Z_base = (V_base_kV)^2 / S_base_MVA     [Ohms]
       Y_base = 1 / Z_base                     [Siemens]
       I_base = S_base_MVA / (sqrt(3) * V_base_kV)   [kA]
   Base conversion from nameplate rating (S_old, V_old) to system base (S_new, V_new):
       Z_pu,new = Z_pu,old * (S_new / S_old) * (V_old / V_new)^2

2. NODAL ADMITTANCE MATRIX (Y_bus) CONSTRUCTION
   For each transmission line (pi-model) or off-nominal transformer with complex tap t = a * exp(j*phi):
       y_s = 1 / (R + jX),    y_sh = j * (B_total / 2)
       | Y_ii | += (y_s + y_sh) / |t|^2 ,     | Y_jj | += (y_s + y_sh)
       | Y_ij | -= y_s / conj(t)         ,     | Y_ji | -= y_s / t
   And shunt bus elements add: Y_ii += (G_sh + j * B_sh) / S_base.

3. NONLINEAR AC POWER FLOW EQUATIONS (POLAR COORDINATES)
   With V_i = |V_i| exp(j * delta_i) and Y_ik = G_ik + j * B_ik, theta_ik = delta_i - delta_k:
       P_i(delta, |V|) = sum_{k=1..N} |V_i| |V_k| [ G_ik cos(theta_ik) + B_ik sin(theta_ik) ]
       Q_i(delta, |V|) = sum_{k=1..N} |V_i| |V_k| [ G_ik sin(theta_ik) - B_ik cos(theta_ik) ]

4. NEWTON-RAPHSON LINEARIZATION & EXACT ANALYTICAL JACOBIAN
   Mismatch vector:  [ dP ; dQ ] = [ P_spec - P_calc ; Q_spec - Q_calc ]
   Linear system:    [ J1  J2 ] [ d(delta) ]   [ dP ]
                     [ J3  J4 ] [ d(|V|)   ] = [ dQ ]
   where:
     * J1_im = dP_i / d(delta_m):
         (m != i): |V_i| |V_m| (G_im sin(theta_im) - B_im cos(theta_im))
         (m == i): -Q_i - B_ii |V_i|^2
     * J2_im = dP_i / d(|V_m|):
         (m != i): |V_i| (G_im cos(theta_im) + B_im sin(theta_im))
         (m == i): P_i / |V_i| + G_ii |V_i|
     * J3_im = dQ_i / d(delta_m):
         (m != i): -|V_i| |V_m| (G_im cos(theta_im) + B_im sin(theta_im))
         (m == i): P_i - G_ii |V_i|^2
     * J4_im = dQ_i / d(|V_m|):
         (m != i): |V_i| (G_im sin(theta_im) - B_im cos(theta_im))
         (m == i): Q_i / |V_i| - B_ii |V_i|

5. SYMMETRICAL COMPONENTS SHORT-CIRCUIT EQUATIONS (Z_bus = Y_bus^-1)
   Fortescue operator a = exp(j 120 deg). Sequence-to-phase: I_abc = A * [I_0, I_1, I_2]^T.
     * 3-Phase (3P):   I_1 = V_f / (Z_1 + Z_f),   I_2 = I_0 = 0
     * SLG (A-G):      I_0 = I_1 = I_2 = V_f / (Z_0 + Z_1 + Z_2 + 3 Z_f),  I_a = 3 I_1
     * L-L (B-C):      I_1 = -I_2 = V_f / (Z_1 + Z_2 + Z_f),  I_b = -j*sqrt(3)*I_1
     * DLG (B-C-G):    I_1 = V_f / (Z_1 + (Z_2 || (Z_0 + 3 Z_f)))
====================================================================================
""".strip()


def _format_complex_matrix(mat: np.ndarray, labels: list[str], max_dim: int = 10) -> str:
    n = mat.shape[0]
    show_n = min(n, max_dim)
    lines = []
    header = "       " + " ".join(f"{lbl:>17s}" for lbl in labels[:show_n])
    if n > show_n:
        header += f"  ... ({n - show_n} more)"
    lines.append(header)
    for i in range(show_n):
        row_cells = []
        for j in range(show_n):
            c = mat[i, j]
            row_cells.append(f"{c.real:+7.3f}{c.imag:+7.3f}j")
        suffix = " ..." if n > show_n else ""
        lines.append(f"{labels[i]:>6s} " + " ".join(row_cells) + suffix)
    if n > show_n:
        lines.append(f"... showing top-left {show_n}x{show_n} block of {n}x{n} matrix.")
    return "\n".join(lines)


def _format_real_matrix(mat: np.ndarray, row_labels: list[str], col_labels: list[str], max_dim: int = 10) -> str:
    r, c = mat.shape
    sr = min(r, max_dim)
    sc = min(c, max_dim)
    lines = ["       " + " ".join(f"{lbl:>10s}" for lbl in col_labels[:sc])]
    for i in range(sr):
        vals = " ".join(f"{mat[i, j]:+10.4f}" for j in range(sc))
        lines.append(f"{row_labels[i]:>6s} {vals}")
    if r > sr or c > sc:
        lines.append(f"... showing {sr}x{sc} block of {r}x{c} Jacobian.")
    return "\n".join(lines)


class MathInspectorPanel(ttk.Frame):
    """Displays mathematical theory, live Ybus, Jacobian matrices, and Ybus heatmap."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, style="Card.TFrame")
        self.system: PowerSystem | None = None
        self.pf_result: PowerFlowResult | None = None

        top = ttk.Frame(self, style="Card.TFrame", padding=(10, 6))
        top.pack(fill="x")
        ttk.Label(
            top,
            text="Mathematical Formulation, Live Ybus & Analytical Jacobian Inspector",
            style="Section.TLabel",
        ).pack(side="left")
        ttk.Button(
            top,
            text="Export Live Math Report (.md)",
            style="Accent.TButton",
            command=self._export_math_report,
        ).pack(side="right")

        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        left = ttk.Frame(paned, style="Card.TFrame")
        right = ttk.Frame(paned, style="Card.TFrame")
        paned.add(left, weight=3)
        paned.add(right, weight=2)

        self.text = tk.Text(
            left,
            wrap="none",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=("Consolas", 9),
            insertbackground=COLORS["text_primary"],
            relief="flat",
            padx=10,
            pady=10,
        )
        ysb = ttk.Scrollbar(left, orient="vertical", command=self.text.yview)
        xsb = ttk.Scrollbar(left, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)

        self.fig = Figure(figsize=(4.5, 4.5), dpi=100, facecolor=COLORS["bg_panel"])
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def update_view(self, system: PowerSystem, pf_result: PowerFlowResult | None) -> None:
        self.system = system
        self.pf_result = pf_result

        ybus = pf_result.ybus if pf_result is not None else build_ybus(system)
        buses = system.sorted_buses()
        bus_labels = [f"B{b.bus_id}" for b in buses]

        sections = [MATHEMATICAL_SUMMARY, ""]
        sections.append(f"LIVE SYSTEM Y_bus MATRIX ({len(buses)} x {len(buses)} on {system.base_mva:.1f} MVA base):")
        sections.append(_format_complex_matrix(ybus, bus_labels, max_dim=8))

        if pf_result is not None and pf_result.first_jacobian is not None:
            sections.append("")
            sections.append(f"ITERATION 0 MISMATCH VECTOR [dP; dQ] (pu) — {pf_result.method}:")
            if pf_result.initial_mismatch_vector is not None:
                m_lines = [
                    f"  {lbl:>5s} : {val:+.6f} pu"
                    for lbl, val in zip(pf_result.jacobian_labels, pf_result.initial_mismatch_vector)
                ]
                sections.extend(m_lines[:20])
                if len(m_lines) > 20:
                    sections.append(f"  ... ({len(m_lines) - 20} more entries)")

            sections.append("")
            sections.append("ITERATION 0 ANALYTICAL JACOBIAN J^(0) = [[J1, J2], [J3, J4]]:")
            sections.append(
                _format_real_matrix(
                    pf_result.first_jacobian,
                    pf_result.jacobian_labels,
                    pf_result.jacobian_labels,
                    max_dim=10,
                )
            )
            if pf_result.last_jacobian is not None:
                cond = float(np.linalg.cond(pf_result.last_jacobian))
                sections.append(f"\nFinal Jacobian Condition Number kappa(J) = {cond:.3f}")
        elif pf_result is not None:
            sections.append(f"\nSolver ({pf_result.method}) converged={pf_result.converged} in {pf_result.iterations} iterations.")

        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", "\n".join(sections))
        self.text.configure(state="disabled")

        # Plot |Ybus| magnitude heatmap
        self.ax.clear()
        mag = np.abs(ybus)
        self.ax.imshow(np.log1p(mag), cmap="viridis", aspect="auto")
        self.ax.set_title(f"|Ybus| Sparsity & Magnitude ({len(buses)}x{len(buses)})", color=COLORS["text_primary"], fontsize=9.5, fontweight="bold")
        self.ax.set_xlabel("Bus Index", color=COLORS["text_secondary"], fontsize=8)
        self.ax.set_ylabel("Bus Index", color=COLORS["text_secondary"], fontsize=8)
        self.ax.tick_params(colors=COLORS["text_secondary"], labelsize=7.5)
        self.fig.tight_layout(pad=0.8)
        self.canvas.draw_idle()

    def _export_math_report(self) -> None:
        if not self.system:
            return
        path = filedialog.asksaveasfilename(
            title="Save Live Mathematical Report",
            defaultextension=".md",
            initialfile=f"{self.system.name.replace(' ', '_')}_Math_Report.md",
            filetypes=[("Markdown Report", "*.md"), ("All Files", "*.*")],
        )
        if not path:
            return
        content = self.text.get("1.0", "end")
        Path(path).write_text(f"# {self.system.name} — Mathematical Analysis\n\n```text\n{content}\n```\n", encoding="utf-8")
        messagebox.showinfo("Exported", f"Mathematical report saved to:\n{path}")
