"""Interactive Single-Line Diagram (SLD) Canvas with ETAP-style symbology and drag-to-arrange."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle
import networkx as nx

from psa_engine.models import PowerSystem
from psa_engine.power_flow import PowerFlowResult
from psa_engine.short_circuit import FaultResult
from psa_gui.theme import COLORS


class SingleLineDiagramPanel(ttk.Frame):
    """Matplotlib-based interactive SLD viewer and layout editor for 3-to-30 bus networks."""

    def __init__(self, parent: tk.Misc, on_bus_double_click=None) -> None:
        super().__init__(parent, style="Card.TFrame")
        self.on_bus_double_click = on_bus_double_click
        self.system: PowerSystem | None = None
        self.pf_result: PowerFlowResult | None = None
        self.fault_result: FaultResult | None = None
        self._bus_coords: dict[int, tuple[float, float]] = {}
        self._dragging_bus: int | None = None

        # Top control strip inside SLD
        ctrl = ttk.Frame(self, style="Card.TFrame", padding=(8, 6))
        ctrl.pack(fill="x")
        ttk.Label(
            ctrl,
            text="Interactive Single-Line Diagram  (Drag any bus to rearrange | Double-click bus to edit)",
            style="Muted.TLabel",
        ).pack(side="left")
        self.show_flows_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            ctrl,
            text="Show MW/MVAR Flows",
            variable=self.show_flows_var,
            command=self.redraw,
        ).pack(side="right", padx=6)
        ttk.Button(ctrl, text="Auto-Layout", command=self.auto_layout).pack(side="right", padx=4)

        self.fig = Figure(figsize=(8.0, 5.6), dpi=100, facecolor=COLORS["canvas_bg"])
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("button_release_event", self._on_release)

    def set_data(
        self,
        system: PowerSystem,
        pf_result: PowerFlowResult | None = None,
        fault_result: FaultResult | None = None,
    ) -> None:
        self.system = system
        self.pf_result = pf_result
        self.fault_result = fault_result
        self._ensure_coords()
        self.redraw()

    def _ensure_coords(self) -> None:
        if not self.system:
            return
        missing = [b for b in self.system.buses if b.x_pos is None or b.y_pos is None]
        if missing:
            self._compute_spring_layout(only_missing=True)
        self._bus_coords = {
            b.bus_id: (float(b.x_pos or 50.0), float(b.y_pos or 50.0))
            for b in self.system.buses
        }

    def auto_layout(self) -> None:
        if not self.system:
            return
        self._compute_spring_layout(only_missing=False)
        self.redraw()

    def _compute_spring_layout(self, only_missing: bool = False) -> None:
        if not self.system:
            return
        g = nx.Graph()
        for b in self.system.buses:
            g.add_node(b.bus_id)
        for br in self.system.branches:
            if br.in_service:
                g.add_edge(br.from_bus, br.to_bus)
        n = len(self.system.buses)
        if n <= 6:
            pos = nx.circular_layout(g)
        else:
            pos = nx.kamada_kawai_layout(g) if nx.is_connected(g) else nx.spring_layout(g, seed=7)

        xs = [p[0] for p in pos.values()]
        ys = [p[1] for p in pos.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x = max(max_x - min_x, 1e-6)
        span_y = max(max_y - min_y, 1e-6)

        for b in self.system.buses:
            if only_missing and b.x_pos is not None and b.y_pos is not None:
                continue
            nx_x = 12.0 + 76.0 * (pos[b.bus_id][0] - min_x) / span_x
            nx_y = 14.0 + 72.0 * (pos[b.bus_id][1] - min_y) / span_y
            b.x_pos = round(nx_x, 2)
            b.y_pos = round(nx_y, 2)
        self._bus_coords = {
            b.bus_id: (float(b.x_pos or 50.0), float(b.y_pos or 50.0))
            for b in self.system.buses
        }

    def redraw(self) -> None:
        ax = self.ax
        ax.clear()
        ax.set_facecolor(COLORS["canvas_bg"])
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 100)
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor(COLORS["border"])

        if not self.system:
            self.canvas.draw_idle()
            return

        n_buses = len(self.system.buses)
        compact = n_buses > 12

        bus_res_map = {}
        if self.pf_result is not None and not self.pf_result.bus_results.empty:
            for _, row in self.pf_result.bus_results.iterrows():
                bus_res_map[int(row["Bus ID"])] = row

        br_res_map = {}
        if self.pf_result is not None and not self.pf_result.branch_results.empty:
            for _, row in self.pf_result.branch_results.iterrows():
                br_res_map[int(row["Branch ID"])] = row

        # Draw grid lines subtly for CAD feel
        for gx in range(10, 100, 10):
            ax.axvline(gx, color="#172235", linewidth=0.6, zorder=0)
            ax.axhline(gx, color="#172235", linewidth=0.6, zorder=0)

        # Track parallel branches to slightly offset curves
        pair_counts: dict[tuple[int, int], int] = {}

        for br in self.system.branches:
            x1, y1 = self._bus_coords[br.from_bus]
            x2, y2 = self._bus_coords[br.to_bus]
            key = (min(br.from_bus, br.to_bus), max(br.from_bus, br.to_bus))
            occ = pair_counts.get(key, 0)
            pair_counts[key] = occ + 1

            dx, dy = x2 - x1, y2 - y1
            dist = max(math.hypot(dx, dy), 1e-6)
            perp_x, perp_y = -dy / dist, dx / dist
            offset = (occ - 0.5) * 2.4 if occ > 0 else 0.0

            ox1, oy1 = x1 + perp_x * offset, y1 + perp_y * offset
            ox2, oy2 = x2 + perp_x * offset, y2 + perp_y * offset

            row = br_res_map.get(br.branch_id)
            if not br.in_service:
                line_color = "#475569"
                ls = "--"
                lw = 1.4
            elif row is not None:
                loading = float(row["Loading (%)"])
                if loading > 100.0:
                    line_color = COLORS["danger"]
                    lw = 2.6
                elif loading > 75.0:
                    line_color = COLORS["warning"]
                    lw = 2.2
                else:
                    line_color = "#38bdf8"
                    lw = 1.8
                ls = "-"
            else:
                line_color = "#64748b"
                ls = "-"
                lw = 1.7

            ax.plot([ox1, ox2], [oy1, oy2], color=line_color, linestyle=ls, linewidth=lw, zorder=1)

            mx, my = 0.5 * (ox1 + ox2), 0.5 * (oy1 + oy2)
            # ETAP-style two-circle transformer symbol at midpoint
            if br.branch_type == "Transformer":
                ux, uy = dx / dist, dy / dist
                r_c = 1.45 if not compact else 1.05
                c1 = Circle((mx - ux * r_c * 0.65, my - uy * r_c * 0.65), r_c, fill=True, facecolor=COLORS["canvas_bg"], edgecolor="#fbbf24", lw=1.4, zorder=3)
                c2 = Circle((mx + ux * r_c * 0.65, my + uy * r_c * 0.65), r_c, fill=True, facecolor=COLORS["canvas_bg"], edgecolor="#fbbf24", lw=1.4, zorder=3)
                ax.add_patch(c1)
                ax.add_patch(c2)

            if br.in_service and row is not None and self.show_flows_var.get():
                p_from = float(row["P From (MW)"])
                q_from = float(row["Q From (MVAR)"])
                loading = float(row["Loading (%)"])
                # Direction arrow along active power flow
                if p_from >= 0:
                    ax_s, ay_s, ax_e, ay_e = ox1, oy1, ox2, oy2
                else:
                    ax_s, ay_s, ax_e, ay_e = ox2, oy2, ox1, oy1
                p_mx1 = ax_s + 0.38 * (ax_e - ax_s)
                p_my1 = ay_s + 0.38 * (ay_e - ay_s)
                p_mx2 = ax_s + 0.62 * (ax_e - ax_s)
                p_my2 = ay_s + 0.62 * (ay_e - ay_s)
                arrow = FancyArrowPatch(
                    (p_mx1, p_my1),
                    (p_mx2, p_my2),
                    arrowstyle="-|>",
                    mutation_scale=10 if not compact else 7,
                    color=line_color,
                    lw=1.2,
                    zorder=2,
                )
                ax.add_patch(arrow)

                if not compact or n_buses <= 14:
                    lbl = f"{abs(p_from):.1f}MW\n({loading:.0f}%)"
                    if n_buses <= 6:
                        lbl = f"{p_from:+.1f} MW\n{q_from:+.1f} MVAR ({loading:.0f}%)"
                    ax.text(
                        mx,
                        my + (2.3 if br.branch_type == "Transformer" else 1.2),
                        lbl,
                        color="#cbd5e1",
                        fontsize=7.2 if not compact else 6.0,
                        ha="center",
                        va="bottom",
                        bbox=dict(boxstyle="round,pad=0.15", fc="#0f172a", ec="none", alpha=0.8),
                        zorder=4,
                    )

        # Draw Busbars, Generators, Loads, Fault Markers
        for b in self.system.buses:
            x, y = self._bus_coords[b.bus_id]
            row = bus_res_map.get(b.bus_id)
            v_pu = float(row["V (pu)"]) if row is not None else b.vm_pu
            ang_deg = float(row["Angle (deg)"]) if row is not None else b.va_deg
            status = str(row["Status"]) if row is not None else "Normal"

            if status in ("Undervoltage", "Overvoltage"):
                bar_color = COLORS["danger"]
            elif b.bus_type == "Slack":
                bar_color = COLORS["slack"]
            elif b.bus_type == "PV":
                bar_color = COLORS["pv"]
            else:
                bar_color = COLORS["pq"]

            bar_w = 5.2 if not compact else 3.4
            bar_h = 1.4 if not compact else 1.1
            bus_rect = Rectangle(
                (x - bar_w / 2, y - bar_h / 2),
                bar_w,
                bar_h,
                facecolor=bar_color,
                edgecolor="#ffffff",
                linewidth=1.1,
                zorder=5,
            )
            ax.add_patch(bus_rect)

            # Generator symbol above busbar
            if b.bus_type in ("Slack", "PV") or b.p_gen_mw > 0:
                gy = y + (4.2 if not compact else 2.8)
                ax.plot([x, x], [y + bar_h / 2, gy - 1.5], color=bar_color, lw=1.3, zorder=4)
                gen_r = 1.8 if not compact else 1.2
                g_circ = Circle((x, gy), gen_r, facecolor="#0f172a", edgecolor=bar_color, lw=1.6, zorder=6)
                ax.add_patch(g_circ)
                ax.text(
                    x,
                    gy,
                    "S" if b.bus_type == "Slack" else "G",
                    color=bar_color,
                    fontsize=7.5 if not compact else 6.0,
                    fontweight="bold",
                    ha="center",
                    va="center",
                    zorder=7,
                )

            # Load arrow below busbar
            if abs(b.p_load_mw) > 0.01 or abs(b.q_load_mvar) > 0.01:
                ly = y - (4.2 if not compact else 2.8)
                arr = FancyArrowPatch(
                    (x, y - bar_h / 2),
                    (x, ly),
                    arrowstyle="-|>",
                    mutation_scale=9 if not compact else 7,
                    color="#f472b6",
                    lw=1.3,
                    zorder=4,
                )
                ax.add_patch(arr)
                if not compact:
                    ax.text(
                        x,
                        ly - 1.2,
                        f"{b.p_load_mw:.0f}MW",
                        color="#f9a8d4",
                        fontsize=6.8,
                        ha="center",
                        va="top",
                        zorder=6,
                    )

            # Fault indicator
            if self.fault_result and self.fault_result.fault_bus_id == b.bus_id:
                ax.scatter(
                    [x],
                    [y],
                    s=260 if not compact else 150,
                    marker="*",
                    color="#ef4444",
                    edgecolors="#fde047",
                    linewidths=1.2,
                    zorder=8,
                )

            # Bus label
            label_y = y + (7.0 if (b.bus_type in ("Slack", "PV") or b.p_gen_mw > 0) else 2.4)
            if compact:
                label_y = y + 2.5
            txt = f"B{b.bus_id}\n{v_pu:.3f}∠{ang_deg:.1f}°" if not compact else f"B{b.bus_id} ({v_pu:.3f})"
            ax.text(
                x,
                label_y,
                txt,
                color="#f8fafc",
                fontsize=7.8 if not compact else 6.3,
                fontweight="bold",
                ha="center",
                va="bottom",
                bbox=dict(boxstyle="round,pad=0.18", fc="#1e293b", ec=bar_color, lw=0.7, alpha=0.9),
                zorder=9,
            )

        ax.set_title(
            f"{self.system.name}  |  {n_buses} Buses, {len(self.system.branches)} Branches  |  Base {self.system.base_mva:.0f} MVA",
            color=COLORS["text_primary"],
            fontsize=10,
            fontweight="bold",
            pad=8,
        )
        self.fig.tight_layout(pad=0.6)
        self.canvas.draw_idle()

    def _find_bus_near(self, x: float | None, y: float | None) -> int | None:
        if x is None or y is None or not self.system:
            return None
        best_id = None
        best_d = 4.5
        for bid, (bx, by) in self._bus_coords.items():
            d = math.hypot(x - bx, y - by)
            if d < best_d:
                best_d = d
                best_id = bid
        return best_id

    def _on_press(self, event) -> None:
        if event.inaxes != self.ax:
            return
        bid = self._find_bus_near(event.xdata, event.ydata)
        if bid is None:
            return
        if event.dblclick and self.on_bus_double_click:
            self.on_bus_double_click(bid)
            return
        self._dragging_bus = bid

    def _on_motion(self, event) -> None:
        if self._dragging_bus is None or event.inaxes != self.ax:
            return
        if event.xdata is None or event.ydata is None or not self.system:
            return
        nx_x = max(5.0, min(95.0, float(event.xdata)))
        nx_y = max(6.0, min(94.0, float(event.ydata)))
        self._bus_coords[self._dragging_bus] = (nx_x, nx_y)
        bus = self.system.get_bus(self._dragging_bus)
        bus.x_pos = round(nx_x, 2)
        bus.y_pos = round(nx_y, 2)
        self.redraw()

    def _on_release(self, _event) -> None:
        self._dragging_bus = None
