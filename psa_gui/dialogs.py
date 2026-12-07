"""Modal dialogs for designing 3-to-30 bus networks and editing buses/branches."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from psa_engine.models import Branch, Bus
from psa_gui.theme import COLORS


class NBusDesignerDialog(tk.Toplevel):
    """Parametric 3-to-30 Bus Network Generator dialog."""

    def __init__(self, parent: tk.Misc, current_n: int = 3) -> None:
        super().__init__(parent)
        self.title("3-to-30 Bus System Designer")
        self.configure(bg=COLORS["bg_panel"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result: dict | None = None

        frame = ttk.Frame(self, style="Card.TFrame", padding=18)
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame,
            text="Parametric N-Bus Network Designer (3 to 30 Buses)",
            style="Section.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        ttk.Label(frame, text="Number of Buses (3 - 30):", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=6
        )
        self.n_var = tk.IntVar(value=max(3, min(30, current_n)))
        n_box = ttk.Frame(frame, style="Card.TFrame")
        n_box.grid(row=1, column=1, sticky="ew", pady=6)
        self.scale = tk.Scale(
            n_box,
            from_=3,
            to=30,
            orient="horizontal",
            variable=self.n_var,
            bg=COLORS["bg_panel"],
            fg=COLORS["text_primary"],
            highlightthickness=0,
            troughcolor=COLORS["bg_surface"],
            activebackground=COLORS["accent"],
            length=170,
        )
        self.scale.pack(side="left", padx=(0, 8))
        ttk.Spinbox(n_box, from_=3, to=30, textvariable=self.n_var, width=5).pack(side="left")

        ttk.Label(frame, text="Network Topology:", style="Card.TLabel").grid(
            row=2, column=0, sticky="w", pady=6
        )
        self.topo_var = tk.StringVar(value="Meshed Transmission")
        ttk.Combobox(
            frame,
            textvariable=self.topo_var,
            values=["Meshed Transmission", "Radial Feeder", "Multi-Voltage Grid"],
            state="readonly",
            width=24,
        ).grid(row=2, column=1, sticky="ew", pady=6)

        ttk.Label(frame, text="Nominal Base Voltage (kV):", style="Card.TLabel").grid(
            row=3, column=0, sticky="w", pady=6
        )
        self.kv_var = tk.StringVar(value="138.0")
        ttk.Combobox(
            frame,
            textvariable=self.kv_var,
            values=["13.8", "33.0", "69.0", "138.0", "230.0", "345.0"],
            width=24,
        ).grid(row=3, column=1, sticky="ew", pady=6)

        ttk.Label(frame, text="System Base MVA:", style="Card.TLabel").grid(
            row=4, column=0, sticky="w", pady=6
        )
        self.mva_var = tk.StringVar(value="100.0")
        ttk.Entry(frame, textvariable=self.mva_var, width=26).grid(row=4, column=1, sticky="ew", pady=6)

        ttk.Label(frame, text="Design Seed:", style="Card.TLabel").grid(
            row=5, column=0, sticky="w", pady=6
        )
        self.seed_var = tk.IntVar(value=42)
        ttk.Spinbox(frame, from_=1, to=9999, textvariable=self.seed_var, width=24).grid(
            row=5, column=1, sticky="ew", pady=6
        )

        btns = ttk.Frame(frame, style="Card.TFrame")
        btns.grid(row=6, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="Generate Network", style="Accent.TButton", command=self._on_ok).pack(
            side="right"
        )

    def _on_ok(self) -> None:
        try:
            n_val = int(self.n_var.get())
            if not (3 <= n_val <= 30):
                raise ValueError("Bus count must be between 3 and 30.")
            kv = float(self.kv_var.get())
            mva = float(self.mva_var.get())
            if kv <= 0 or mva <= 0:
                raise ValueError("Base kV and Base MVA must be positive.")
            seed = int(self.seed_var.get())
        except Exception as exc:
            messagebox.showerror("Invalid Input", str(exc), parent=self)
            return

        self.result = {
            "n_buses": n_val,
            "topology": self.topo_var.get(),
            "base_kv": kv,
            "base_mva": mva,
            "seed": seed,
        }
        self.destroy()


class BusEditorDialog(tk.Toplevel):
    """Add or edit a Bus element."""

    def __init__(self, parent: tk.Misc, bus: Bus | None = None, next_id: int = 1) -> None:
        super().__init__(parent)
        self.title("Edit Bus" if bus else "Add Bus")
        self.configure(bg=COLORS["bg_panel"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result: Bus | None = None
        self._orig = bus

        b = bus or Bus(bus_id=next_id, name=f"Bus {next_id}", bus_type="PQ")
        frame = ttk.Frame(self, style="Card.TFrame", padding=16)
        frame.pack(fill="both", expand=True)

        fields = [
            ("Bus ID:", str(b.bus_id), False if bus else True),
            ("Name:", b.name, True),
            ("Base kV:", str(b.base_kv), True),
            ("V mag (pu):", str(b.vm_pu), True),
            ("Angle (deg):", str(b.va_deg), True),
            ("P Gen (MW):", str(b.p_gen_mw), True),
            ("Q Gen (MVAR):", str(b.q_gen_mvar), True),
            ("P Load (MW):", str(b.p_load_mw), True),
            ("Q Load (MVAR):", str(b.q_load_mvar), True),
            ("Q Min (MVAR):", str(b.q_min_mvar), True),
            ("Q Max (MVAR):", str(b.q_max_mvar), True),
            ("Shunt B (MVAR):", str(b.b_shunt_mvar), True),
            ("Gen X1'' (pu):", str(b.gen_x1_pu), True),
        ]

        self.vars: dict[str, tk.StringVar] = {}
        row = 0
        ttk.Label(frame, text="Bus Type:", style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=4)
        self.type_var = tk.StringVar(value=b.bus_type)
        ttk.Combobox(
            frame, textvariable=self.type_var, values=["Slack", "PV", "PQ"], state="readonly", width=20
        ).grid(row=row, column=1, sticky="ew", pady=4)
        row += 1

        for label, val, editable in fields:
            ttk.Label(frame, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=val)
            entry = ttk.Entry(frame, textvariable=var, width=22, state="normal" if editable else "disabled")
            entry.grid(row=row, column=1, sticky="ew", pady=3)
            self.vars[label] = var
            row += 1

        btns = ttk.Frame(frame, style="Card.TFrame")
        btns.grid(row=row, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="Save Bus", style="Accent.TButton", command=self._on_save).pack(side="right")

    def _on_save(self) -> None:
        try:
            bid = int(self.vars["Bus ID:"].get())
            base_kv = float(self.vars["Base kV:"].get())
            vm = float(self.vars["V mag (pu):"].get())
            if base_kv <= 0 or vm <= 0:
                raise ValueError("Base kV and V mag must be positive.")
            self.result = Bus(
                bus_id=bid,
                name=self.vars["Name:"].get().strip() or f"Bus {bid}",
                bus_type=self.type_var.get(),  # type: ignore[arg-type]
                base_kv=base_kv,
                vm_pu=vm,
                va_deg=float(self.vars["Angle (deg):"].get()),
                p_gen_mw=float(self.vars["P Gen (MW):"].get()),
                q_gen_mvar=float(self.vars["Q Gen (MVAR):"].get()),
                p_load_mw=float(self.vars["P Load (MW):"].get()),
                q_load_mvar=float(self.vars["Q Load (MVAR):"].get()),
                q_min_mvar=float(self.vars["Q Min (MVAR):"].get()),
                q_max_mvar=float(self.vars["Q Max (MVAR):"].get()),
                b_shunt_mvar=float(self.vars["Shunt B (MVAR):"].get()),
                gen_x1_pu=float(self.vars["Gen X1'' (pu):"].get()),
                gen_x2_pu=self._orig.gen_x2_pu if self._orig else float(self.vars["Gen X1'' (pu):"].get()),
                gen_x0_pu=self._orig.gen_x0_pu if self._orig else 0.05,
                x_pos=self._orig.x_pos if self._orig else None,
                y_pos=self._orig.y_pos if self._orig else None,
            )
        except Exception as exc:
            messagebox.showerror("Invalid Bus Parameter", str(exc), parent=self)
            return
        self.destroy()


class BranchEditorDialog(tk.Toplevel):
    """Add or edit a Transmission Line or Transformer branch."""

    def __init__(
        self,
        parent: tk.Misc,
        bus_ids: list[int],
        branch: Branch | None = None,
        next_id: int = 1,
    ) -> None:
        super().__init__(parent)
        self.title("Edit Branch" if branch else "Add Branch")
        self.configure(bg=COLORS["bg_panel"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result: Branch | None = None

        br = branch or Branch(
            branch_id=next_id,
            from_bus=bus_ids[0],
            to_bus=bus_ids[-1] if len(bus_ids) > 1 else bus_ids[0],
        )
        frame = ttk.Frame(self, style="Card.TFrame", padding=16)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Branch Type:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        self.type_var = tk.StringVar(value=br.branch_type)
        ttk.Combobox(
            frame, textvariable=self.type_var, values=["Line", "Transformer"], state="readonly", width=20
        ).grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(frame, text="From Bus:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.from_var = tk.IntVar(value=br.from_bus)
        ttk.Combobox(frame, textvariable=self.from_var, values=bus_ids, state="readonly", width=20).grid(
            row=1, column=1, sticky="ew", pady=4
        )

        ttk.Label(frame, text="To Bus:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=4)
        self.to_var = tk.IntVar(value=br.to_bus)
        ttk.Combobox(frame, textvariable=self.to_var, values=bus_ids, state="readonly", width=20).grid(
            row=2, column=1, sticky="ew", pady=4
        )

        ttk.Label(frame, text="Winding Config:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=4)
        self.winding_var = tk.StringVar(value=br.winding_config)
        ttk.Combobox(
            frame,
            textvariable=self.winding_var,
            values=["Line", "Yg-Yg", "Yg-D", "D-Yg", "D-D", "Y-Y"],
            state="readonly",
            width=20,
        ).grid(row=3, column=1, sticky="ew", pady=4)

        entries = [
            ("Name:", br.name or f"Br {br.branch_id}"),
            ("R1 (pu):", str(br.r_pu)),
            ("X1 (pu):", str(br.x_pu)),
            ("Total B (pu):", str(br.b_total_pu)),
            ("Tap Ratio (pu):", str(br.tap_ratio)),
            ("Phase Shift (deg):", str(br.phase_shift_deg)),
            ("Rating (MVA):", str(br.rate_a_mva)),
            ("Length (km):", str(br.length_km)),
        ]
        self.vars: dict[str, tk.StringVar] = {}
        row = 4
        for label, val in entries:
            ttk.Label(frame, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=val)
            ttk.Entry(frame, textvariable=var, width=22).grid(row=row, column=1, sticky="ew", pady=3)
            self.vars[label] = var
            row += 1

        self.in_service_var = tk.BooleanVar(value=br.in_service)
        ttk.Checkbutton(frame, text="In Service", variable=self.in_service_var).grid(
            row=row, column=1, sticky="w", pady=4
        )
        row += 1
        self._bid = br.branch_id

        btns = ttk.Frame(frame, style="Card.TFrame")
        btns.grid(row=row, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="Save Branch", style="Accent.TButton", command=self._on_save).pack(side="right")

    def _on_save(self) -> None:
        try:
            u = int(self.from_var.get())
            v = int(self.to_var.get())
            if u == v:
                raise ValueError("From Bus and To Bus cannot be the same.")
            r = float(self.vars["R1 (pu):"].get())
            x = float(self.vars["X1 (pu):"].get())
            tap = float(self.vars["Tap Ratio (pu):"].get())
            if abs(r) < 1e-12 and abs(x) < 1e-12:
                raise ValueError("Impedance R + jX cannot be zero.")
            if tap <= 0:
                raise ValueError("Tap ratio must be > 0.")
            self.result = Branch(
                branch_id=self._bid,
                from_bus=u,
                to_bus=v,
                branch_type=self.type_var.get(),  # type: ignore[arg-type]
                r_pu=r,
                x_pu=x,
                b_total_pu=float(self.vars["Total B (pu):"].get()),
                tap_ratio=tap,
                phase_shift_deg=float(self.vars["Phase Shift (deg):"].get()),
                winding_config=self.winding_var.get(),  # type: ignore[arg-type]
                rate_a_mva=float(self.vars["Rating (MVA):"].get()),
                length_km=float(self.vars["Length (km):"].get()),
                in_service=bool(self.in_service_var.get()),
                name=self.vars["Name:"].get().strip() or f"{u}-{v}",
            )
        except Exception as exc:
            messagebox.showerror("Invalid Branch Parameter", str(exc), parent=self)
            return
        self.destroy()
