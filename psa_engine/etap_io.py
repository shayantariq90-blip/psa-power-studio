"""ETAP DataX CSV Bundle, IEEE Common Data Format (CDF), and JSON project I/O."""

from __future__ import annotations

from dataclasses import asdict
import json
import math
from pathlib import Path
import pandas as pd

from psa_engine.models import Branch, Bus, PowerSystem


def export_etap_datax_bundle(system: PowerSystem, output_dir: str | Path) -> list[Path]:
    """Export the PowerSystem into an ETAP DataX / Excel-ready CSV folder.

    Converts per-unit branch impedances to physical Ohms and amps using Z_base = kV^2 / MVA_base
    so engineers can paste or DataX-import directly into ETAP elements.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    buses = system.sorted_buses()
    bus_map = {b.bus_id: b for b in buses}

    # 1. System Settings
    sys_df = pd.DataFrame(
        [
            {
                "Project_Name": system.name,
                "Base_MVA": system.base_mva,
                "Frequency_Hz": system.frequency_hz,
                "Bus_Count": len(buses),
                "Branch_Count": len(system.branches),
                "ETAP_Standard": "ANSI / IEEE",
                "Description": system.description,
            }
        ]
    )
    p = out / "ETAP_System_Settings.csv"
    sys_df.to_csv(p, index=False)
    created.append(p)

    # 2. Bus Data
    bus_rows = []
    for b in buses:
        bus_rows.append(
            {
                "Bus_ID": b.bus_id,
                "ETAP_Bus_Name": f"Bus_{b.bus_id}",
                "Description": b.name,
                "Nominal_kV": b.base_kv,
                "Bus_Type": b.bus_type,
                "Initial_V_pct": round(b.vm_pu * 100.0, 4),
                "Initial_Angle_deg": round(b.va_deg, 4),
                "V_Min_pct": round(b.v_min_pu * 100.0, 2),
                "V_Max_pct": round(b.v_max_pu * 100.0, 2),
                "Shunt_G_MW": b.g_shunt_mw,
                "Shunt_B_MVAR": b.b_shunt_mvar,
                "X_Pos": b.x_pos if b.x_pos is not None else 50.0,
                "Y_Pos": b.y_pos if b.y_pos is not None else 50.0,
            }
        )
    p = out / "ETAP_Bus_Data.csv"
    pd.DataFrame(bus_rows).to_csv(p, index=False)
    created.append(p)

    # 3. Power Grid (Swing) & Synchronous Generators
    gen_rows = []
    for b in buses:
        if b.bus_type in ("Slack", "PV") or b.p_gen_mw > 0.0:
            s_mva = max(abs(b.p_gen_mw) * 1.25, 100.0) if b.bus_type == "PV" else max(system.base_mva * 2.5, 250.0)
            pf_pct = 85.0
            gen_rows.append(
                {
                    "Element_ID": "U1_PowerGrid" if b.bus_type == "Slack" else f"Gen_{b.bus_id}",
                    "ETAP_Element_Type": "Power Grid" if b.bus_type == "Slack" else "Synchronous Generator",
                    "Connected_Bus_ID": b.bus_id,
                    "Connected_Bus_Name": f"Bus_{b.bus_id}",
                    "Operation_Mode": "Swing" if b.bus_type == "Slack" else "Voltage Control",
                    "Rated_kV": b.base_kv,
                    "Rated_MVA": round(s_mva, 2),
                    "Dispatch_MW": b.p_gen_mw,
                    "Scheduled_V_pct": round(b.vm_pu * 100.0, 4),
                    "Scheduled_Angle_deg": b.va_deg if b.bus_type == "Slack" else 0.0,
                    "PF_pct": pf_pct,
                    "Q_Min_MVAR": b.q_min_mvar,
                    "Q_Max_MVAR": b.q_max_mvar,
                    "X1_pp_pu_sysbase": b.gen_x1_pu,
                    "X2_pu_sysbase": b.gen_x2_pu,
                    "X0_pu_sysbase": b.gen_x0_pu,
                    "Xn_pu_sysbase": b.gen_xn_pu,
                    "Grounded": b.gen_grounded,
                }
            )
    p = out / "ETAP_PowerGrid_And_Generators.csv"
    pd.DataFrame(gen_rows).to_csv(p, index=False)
    created.append(p)

    # 4. Static / Lump Loads
    load_rows = []
    for b in buses:
        if abs(b.p_load_mw) > 1e-9 or abs(b.q_load_mvar) > 1e-9:
            s_mva = math.hypot(b.p_load_mw, b.q_load_mvar)
            pf_pct = (100.0 * b.p_load_mw / s_mva) if s_mva > 1e-9 else 100.0
            load_rows.append(
                {
                    "Load_ID": f"Load_{b.bus_id}",
                    "Connected_Bus_ID": b.bus_id,
                    "Connected_Bus_Name": f"Bus_{b.bus_id}",
                    "Rated_kV": b.base_kv,
                    "Load_MVA": round(s_mva, 4),
                    "P_MW": b.p_load_mw,
                    "Q_MVAR": b.q_load_mvar,
                    "PF_pct": round(pf_pct, 2),
                    "ETAP_Load_Model": "100% Constant kVA",
                }
            )
    p = out / "ETAP_Static_Loads.csv"
    pd.DataFrame(load_rows).to_csv(p, index=False)
    created.append(p)

    # 5. Transmission Lines & Impedance Branches
    line_rows = []
    xfmr_rows = []
    for br in system.branches:
        fb = bus_map[br.from_bus]
        tb = bus_map[br.to_bus]
        z_base = (fb.base_kv ** 2) / system.base_mva
        y_base = 1.0 / z_base
        r_ohm = br.r_pu * z_base
        x_ohm = br.x_pu * z_base
        xr_ratio = (br.x_pu / br.r_pu) if abs(br.r_pu) > 1e-9 else 999.0

        if br.branch_type == "Line":
            ampacity = (br.rate_a_mva * 1000.0) / (math.sqrt(3.0) * fb.base_kv)
            line_rows.append(
                {
                    "Line_ID": br.name or f"Line_{br.from_bus}_{br.to_bus}",
                    "Branch_ID": br.branch_id,
                    "From_Bus_ID": br.from_bus,
                    "To_Bus_ID": br.to_bus,
                    "Nominal_kV": fb.base_kv,
                    "Length_km": br.length_km,
                    "R1_pu": br.r_pu,
                    "X1_pu": br.x_pu,
                    "B1_total_pu": br.b_total_pu,
                    "R1_Ohm": round(r_ohm, 5),
                    "X1_Ohm": round(x_ohm, 5),
                    "Y1_Shunt_Total_S": round(br.b_total_pu * y_base, 7),
                    "R0_pu": br.effective_r0(),
                    "X0_pu": br.effective_x0(),
                    "X_R_Ratio": round(xr_ratio, 3),
                    "Rating_MVA": br.rate_a_mva,
                    "Ampacity_A": round(ampacity, 2),
                    "In_Service": br.in_service,
                }
            )
        else:
            z_pct = math.hypot(br.r_pu, br.x_pu) * (br.rate_a_mva / system.base_mva) * 100.0
            xfmr_rows.append(
                {
                    "Transformer_ID": br.name or f"T_{br.from_bus}_{br.to_bus}",
                    "Branch_ID": br.branch_id,
                    "From_Bus_ID": br.from_bus,
                    "To_Bus_ID": br.to_bus,
                    "Primary_kV": fb.base_kv,
                    "Secondary_kV": tb.base_kv,
                    "Rating_MVA": br.rate_a_mva,
                    "Z_pct_on_Rating": round(z_pct, 4),
                    "X_R_Ratio": round(xr_ratio, 3),
                    "R1_pu_sysbase": br.r_pu,
                    "X1_pu_sysbase": br.x_pu,
                    "R0_pu_sysbase": br.effective_r0(),
                    "X0_pu_sysbase": br.effective_x0(),
                    "Tap_Ratio_pu": br.tap_ratio,
                    "Phase_Shift_deg": br.phase_shift_deg,
                    "Winding_Config": br.winding_config,
                    "In_Service": br.in_service,
                }
            )

    p = out / "ETAP_Transmission_Lines.csv"
    pd.DataFrame(line_rows).to_csv(p, index=False)
    created.append(p)

    p = out / "ETAP_TwoWinding_Transformers.csv"
    pd.DataFrame(xfmr_rows).to_csv(p, index=False)
    created.append(p)

    return created


def import_etap_datax_bundle(input_dir: str | Path) -> PowerSystem:
    """Reconstruct a PowerSystem from an ETAP DataX CSV bundle directory."""
    in_dir = Path(input_dir)
    sys_df = pd.read_csv(in_dir / "ETAP_System_Settings.csv")
    bus_df = pd.read_csv(in_dir / "ETAP_Bus_Data.csv")

    gen_path = in_dir / "ETAP_PowerGrid_And_Generators.csv"
    gen_df = pd.read_csv(gen_path) if gen_path.exists() and gen_path.stat().st_size > 2 else pd.DataFrame()

    load_path = in_dir / "ETAP_Static_Loads.csv"
    load_df = pd.read_csv(load_path) if load_path.exists() and load_path.stat().st_size > 2 else pd.DataFrame()

    line_path = in_dir / "ETAP_Transmission_Lines.csv"
    line_df = pd.read_csv(line_path) if line_path.exists() and line_path.stat().st_size > 2 else pd.DataFrame()

    xfmr_path = in_dir / "ETAP_TwoWinding_Transformers.csv"
    xfmr_df = pd.read_csv(xfmr_path) if xfmr_path.exists() and xfmr_path.stat().st_size > 2 else pd.DataFrame()

    sys_row = sys_df.iloc[0]
    gen_by_bus = {}
    if not gen_df.empty:
        for _, r in gen_df.iterrows():
            gen_by_bus[int(r["Connected_Bus_ID"])] = r

    load_by_bus = {}
    if not load_df.empty:
        for _, r in load_df.iterrows():
            load_by_bus[int(r["Connected_Bus_ID"])] = r

    buses: list[Bus] = []
    for _, r in bus_df.iterrows():
        bid = int(r["Bus_ID"])
        g = gen_by_bus.get(bid)
        ld = load_by_bus.get(bid)
        buses.append(
            Bus(
                bus_id=bid,
                name=str(r.get("Description", f"Bus {bid}")),
                bus_type=str(r["Bus_Type"]),  # type: ignore[arg-type]
                base_kv=float(r["Nominal_kV"]),
                vm_pu=float(r["Initial_V_pct"]) / 100.0,
                va_deg=float(r["Initial_Angle_deg"]),
                p_gen_mw=float(g["Dispatch_MW"]) if g is not None else 0.0,
                q_gen_mvar=0.0,
                p_load_mw=float(ld["P_MW"]) if ld is not None else 0.0,
                q_load_mvar=float(ld["Q_MVAR"]) if ld is not None else 0.0,
                q_min_mvar=float(g["Q_Min_MVAR"]) if g is not None else -9999.0,
                q_max_mvar=float(g["Q_Max_MVAR"]) if g is not None else 9999.0,
                g_shunt_mw=float(r.get("Shunt_G_MW", 0.0)),
                b_shunt_mvar=float(r.get("Shunt_B_MVAR", 0.0)),
                v_min_pu=float(r.get("V_Min_pct", 95.0)) / 100.0,
                v_max_pu=float(r.get("V_Max_pct", 105.0)) / 100.0,
                gen_x1_pu=float(g["X1_pp_pu_sysbase"]) if g is not None else 0.15,
                gen_x2_pu=float(g["X2_pu_sysbase"]) if g is not None else 0.15,
                gen_x0_pu=float(g["X0_pu_sysbase"]) if g is not None else 0.05,
                gen_xn_pu=float(g["Xn_pu_sysbase"]) if g is not None else 0.0,
                gen_grounded=bool(g["Grounded"]) if g is not None else True,
                x_pos=float(r["X_Pos"]) if "X_Pos" in r and pd.notna(r["X_Pos"]) else None,
                y_pos=float(r["Y_Pos"]) if "Y_Pos" in r and pd.notna(r["Y_Pos"]) else None,
            )
        )

    branches: list[Branch] = []
    if not line_df.empty:
        for _, r in line_df.iterrows():
            branches.append(
                Branch(
                    branch_id=int(r["Branch_ID"]),
                    from_bus=int(r["From_Bus_ID"]),
                    to_bus=int(r["To_Bus_ID"]),
                    branch_type="Line",
                    r_pu=float(r["R1_pu"]),
                    x_pu=float(r["X1_pu"]),
                    b_total_pu=float(r["B1_total_pu"]),
                    r0_pu=float(r["R0_pu"]) if "R0_pu" in r and pd.notna(r["R0_pu"]) else None,
                    x0_pu=float(r["X0_pu"]) if "X0_pu" in r and pd.notna(r["X0_pu"]) else None,
                    winding_config="Line",
                    rate_a_mva=float(r["Rating_MVA"]),
                    length_km=float(r.get("Length_km", 0.0)),
                    in_service=bool(r.get("In_Service", True)),
                    name=str(r.get("Line_ID", "")),
                )
            )
    if not xfmr_df.empty:
        for _, r in xfmr_df.iterrows():
            branches.append(
                Branch(
                    branch_id=int(r["Branch_ID"]),
                    from_bus=int(r["From_Bus_ID"]),
                    to_bus=int(r["To_Bus_ID"]),
                    branch_type="Transformer",
                    r_pu=float(r["R1_pu_sysbase"]),
                    x_pu=float(r["X1_pu_sysbase"]),
                    b_total_pu=0.0,
                    r0_pu=float(r["R0_pu_sysbase"]) if "R0_pu_sysbase" in r and pd.notna(r["R0_pu_sysbase"]) else None,
                    x0_pu=float(r["X0_pu_sysbase"]) if "X0_pu_sysbase" in r and pd.notna(r["X0_pu_sysbase"]) else None,
                    tap_ratio=float(r.get("Tap_Ratio_pu", 1.0)),
                    phase_shift_deg=float(r.get("Phase_Shift_deg", 0.0)),
                    winding_config=str(r.get("Winding_Config", "Yg-Yg")),  # type: ignore[arg-type]
                    rate_a_mva=float(r["Rating_MVA"]),
                    in_service=bool(r.get("In_Service", True)),
                    name=str(r.get("Transformer_ID", "")),
                )
            )

    branches.sort(key=lambda br: br.branch_id)
    return PowerSystem(
        name=str(sys_row["Project_Name"]),
        base_mva=float(sys_row["Base_MVA"]),
        frequency_hz=float(sys_row["Frequency_Hz"]),
        description=str(sys_row.get("Description", "")),
        buses=buses,
        branches=branches,
    )


def export_ieee_cdf(system: PowerSystem, filepath: str | Path) -> Path:
    """Export the network in standard IEEE Common Data Format (.cdf / .txt) for ETAP/PSS/E."""
    out_path = Path(filepath)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    buses = system.sorted_buses()
    type_code_map = {"PQ": 0, "PV": 2, "Slack": 3}

    lines = [
        f" 04/12/26 PSA_PYTHON {system.base_mva:6.1f}  2026 S {system.name[:24]}",
        f"BUS DATA FOLLOWS{len(buses):24d} ITEMS",
    ]
    for b in buses:
        code = type_code_map[b.bus_type]
        name_12 = f"{b.name[:12]:<12s}"
        g_pu = b.g_shunt_mw / system.base_mva
        b_pu = b.b_shunt_mvar / system.base_mva
        lines.append(
            f"{b.bus_id:4d} {name_12}  1  1 {code:2d} "
            f"{b.vm_pu:6.4f} {b.va_deg:7.3f} "
            f"{b.p_load_mw:8.2f} {b.q_load_mvar:8.2f} "
            f"{b.p_gen_mw:8.2f} {b.q_gen_mvar:8.2f} "
            f"{b.base_kv:7.2f} {b.vm_pu:6.4f} "
            f"{b.q_max_mvar:7.2f} {b.q_min_mvar:7.2f} "
            f"{g_pu:7.4f} {b_pu:7.4f}    0"
        )
    lines.append("-999")
    active_branches = [br for br in system.branches if br.in_service]
    lines.append(f"BRANCH DATA FOLLOWS{len(active_branches):21d} ITEMS")
    for br in active_branches:
        btype = 1 if br.branch_type == "Transformer" else 0
        lines.append(
            f"{br.from_bus:4d} {br.to_bus:4d}  1  1 0 {btype:1d} "
            f"{br.r_pu:10.6f} {br.x_pu:10.6f} {br.b_total_pu:10.6f} "
            f"{int(round(br.rate_a_mva)):5d}     0     0    0  1 "
            f"{br.tap_ratio:7.4f} {br.phase_shift_deg:7.3f}  0.9000  1.1000 0.0050 0"
        )
    lines.append("-999")
    lines.append("END OF DATA")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def save_project_json(system: PowerSystem, filepath: str | Path) -> Path:
    out_path = Path(filepath)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": system.name,
        "base_mva": system.base_mva,
        "frequency_hz": system.frequency_hz,
        "description": system.description,
        "buses": [asdict(b) for b in system.sorted_buses()],
        "branches": [asdict(br) for br in system.branches],
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_path


def load_project_json(filepath: str | Path) -> PowerSystem:
    data = json.loads(Path(filepath).read_text(encoding="utf-8"))
    return PowerSystem(
        name=data["name"],
        base_mva=float(data["base_mva"]),
        frequency_hz=float(data.get("frequency_hz", 60.0)),
        description=data.get("description", ""),
        buses=[Bus(**b) for b in data["buses"]],
        branches=[Branch(**br) for br in data["branches"]],
    )
