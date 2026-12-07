"""Standard benchmark power systems (3-bus, IEEE 5, 9, 14, 30-bus) and parametric 3-30 bus designer."""

from __future__ import annotations

import math
import numpy as np

from psa_engine.models import Branch, Bus, PowerSystem


def create_3bus_research_system() -> PowerSystem:
    """Create the 3-Bus Research & ETAP Benchmark System (138 kV, 100 MVA, 60 Hz).

    Line impedances have exact R/X = 1/3 ratios so Ybus entries are exact rationals:
        y_12 = 5 - j15 pu, y_13 = 1.25 - j3.75 pu, y_23 = 1.6667 - j5 pu.
    """
    buses = [
        Bus(
            bus_id=1,
            name="Bus 1 (Slack Gen)",
            bus_type="Slack",
            base_kv=138.0,
            vm_pu=1.05,
            va_deg=0.0,
            p_gen_mw=0.0,
            q_gen_mvar=0.0,
            p_load_mw=0.0,
            q_load_mvar=0.0,
            gen_x1_pu=0.12,
            gen_x2_pu=0.12,
            gen_x0_pu=0.05,
            x_pos=20.0,
            y_pos=50.0,
        ),
        Bus(
            bus_id=2,
            name="Bus 2 (PV Gen)",
            bus_type="PV",
            base_kv=138.0,
            vm_pu=1.04,
            va_deg=0.0,
            p_gen_mw=60.0,
            q_gen_mvar=0.0,
            p_load_mw=0.0,
            q_load_mvar=0.0,
            q_min_mvar=-80.0,
            q_max_mvar=120.0,
            gen_x1_pu=0.18,
            gen_x2_pu=0.18,
            gen_x0_pu=0.06,
            x_pos=75.0,
            y_pos=78.0,
        ),
        Bus(
            bus_id=3,
            name="Bus 3 (PQ Load)",
            bus_type="PQ",
            base_kv=138.0,
            vm_pu=1.00,
            va_deg=0.0,
            p_gen_mw=0.0,
            q_gen_mvar=0.0,
            p_load_mw=100.0,
            q_load_mvar=35.0,
            x_pos=75.0,
            y_pos=22.0,
        ),
    ]
    branches = [
        Branch(
            branch_id=1,
            from_bus=1,
            to_bus=2,
            branch_type="Line",
            r_pu=0.02,
            x_pu=0.06,
            b_total_pu=0.06,
            r0_pu=0.05,
            x0_pu=0.18,
            rate_a_mva=200.0,
            length_km=30.0,
            name="Line 1-2 (30 km)",
        ),
        Branch(
            branch_id=2,
            from_bus=1,
            to_bus=3,
            branch_type="Line",
            r_pu=0.08,
            x_pu=0.24,
            b_total_pu=0.05,
            r0_pu=0.20,
            x0_pu=0.72,
            rate_a_mva=180.0,
            length_km=120.0,
            name="Line 1-3 (120 km)",
        ),
        Branch(
            branch_id=3,
            from_bus=2,
            to_bus=3,
            branch_type="Line",
            r_pu=0.06,
            x_pu=0.18,
            b_total_pu=0.04,
            r0_pu=0.15,
            x0_pu=0.54,
            rate_a_mva=180.0,
            length_km=90.0,
            name="Line 2-3 (90 km)",
        ),
    ]
    return PowerSystem(
        name="3-Bus Research & ETAP Benchmark",
        base_mva=100.0,
        frequency_hz=60.0,
        description=(
            "138 kV 3-bus looped transmission benchmark with 1 Slack bus, 1 PV generator bus, "
            "and 1 PQ industrial load bus; analytically exact Ybus for hand verification and ETAP cross-check."
        ),
        buses=buses,
        branches=branches,
    )


def create_ieee_5bus_system() -> PowerSystem:
    """Create classic Stagg & El-Abiad 5-bus benchmark (138 kV, 100 MVA)."""
    buses = [
        Bus(1, "North (Slack)", "Slack", 138.0, 1.06, 0.0, 0.0, 0.0, 0.0, 0.0, x_pos=15, y_pos=70),
        Bus(2, "Main (PV)", "PV", 138.0, 1.00, 0.0, 40.0, 0.0, 20.0, 10.0, -50, 100, x_pos=45, y_pos=75),
        Bus(3, "Lake (PQ)", "PQ", 138.0, 1.00, 0.0, 0.0, 0.0, 45.0, 15.0, x_pos=45, y_pos=30),
        Bus(4, "Elm (PQ)", "PQ", 138.0, 1.00, 0.0, 0.0, 0.0, 40.0, 5.0, x_pos=75, y_pos=55),
        Bus(5, "South (PQ)", "PQ", 138.0, 1.00, 0.0, 0.0, 0.0, 60.0, 10.0, x_pos=85, y_pos=25),
    ]
    raw_branches = [
        (1, 2, 0.02, 0.06, 0.06, 150.0),
        (1, 3, 0.08, 0.24, 0.05, 120.0),
        (2, 3, 0.06, 0.18, 0.04, 120.0),
        (2, 4, 0.06, 0.18, 0.04, 120.0),
        (2, 5, 0.04, 0.12, 0.03, 120.0),
        (3, 4, 0.01, 0.03, 0.02, 120.0),
        (4, 5, 0.08, 0.24, 0.05, 120.0),
    ]
    branches = [
        Branch(i + 1, u, v, "Line", r, x, b, rate_a_mva=rate, name=f"L{u}-{v}")
        for i, (u, v, r, x, b, rate) in enumerate(raw_branches)
    ]
    return PowerSystem(
        name="5-Bus Classic Benchmark (Stagg & El-Abiad)",
        base_mva=100.0,
        frequency_hz=60.0,
        description="Classic 5-bus 7-line benchmark from Stagg & El-Abiad.",
        buses=buses,
        branches=branches,
    )


def create_ieee_9bus_system() -> PowerSystem:
    """Create IEEE 9-Bus (WSCC 3-machine, 9-bus) system (100 MVA base)."""
    buses = [
        Bus(1, "Gen 1 (Slack)", "Slack", 16.5, 1.04, 0.0, 0.0, 0.0, 0.0, 0.0, gen_x1_pu=0.0608, gen_x2_pu=0.0608, gen_x0_pu=0.02, x_pos=12, y_pos=50),
        Bus(2, "Gen 2 (PV)", "PV", 18.0, 1.025, 0.0, 163.0, 0.0, 0.0, 0.0, -300, 300, gen_x1_pu=0.1198, gen_x2_pu=0.1198, gen_x0_pu=0.04, x_pos=88, y_pos=80),
        Bus(3, "Gen 3 (PV)", "PV", 13.8, 1.025, 0.0, 85.0, 0.0, 0.0, 0.0, -300, 300, gen_x1_pu=0.1813, gen_x2_pu=0.1813, gen_x0_pu=0.06, x_pos=88, y_pos=20),
        Bus(4, "Bus 4 (230kV)", "PQ", 230.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, x_pos=28, y_pos=50),
        Bus(5, "Bus 5 (Load A)", "PQ", 230.0, 1.0, 0.0, 0.0, 0.0, 125.0, 50.0, x_pos=42, y_pos=75),
        Bus(6, "Bus 6 (Load B)", "PQ", 230.0, 1.0, 0.0, 0.0, 0.0, 90.0, 30.0, x_pos=42, y_pos=25),
        Bus(7, "Bus 7 (230kV)", "PQ", 230.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, x_pos=70, y_pos=75),
        Bus(8, "Bus 8 (Load C)", "PQ", 230.0, 1.0, 0.0, 0.0, 0.0, 100.0, 35.0, x_pos=70, y_pos=50),
        Bus(9, "Bus 9 (230kV)", "PQ", 230.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, x_pos=70, y_pos=25),
    ]
    branches = [
        Branch(1, 1, 4, "Transformer", 0.0, 0.0576, 0.0, winding_config="D-Yg", rate_a_mva=250.0, name="T1 (16.5/230kV)"),
        Branch(2, 4, 5, "Line", 0.010, 0.085, 0.176, rate_a_mva=250.0, name="Line 4-5"),
        Branch(3, 5, 7, "Line", 0.032, 0.161, 0.306, rate_a_mva=250.0, name="Line 5-7"),
        Branch(4, 2, 7, "Transformer", 0.0, 0.0625, 0.0, winding_config="D-Yg", rate_a_mva=250.0, name="T2 (18/230kV)"),
        Branch(5, 7, 8, "Line", 0.0085, 0.072, 0.149, rate_a_mva=250.0, name="Line 7-8"),
        Branch(6, 8, 9, "Line", 0.0119, 0.1008, 0.209, rate_a_mva=250.0, name="Line 8-9"),
        Branch(7, 3, 9, "Transformer", 0.0, 0.0586, 0.0, winding_config="D-Yg", rate_a_mva=250.0, name="T3 (13.8/230kV)"),
        Branch(8, 9, 6, "Line", 0.039, 0.170, 0.358, rate_a_mva=250.0, name="Line 9-6"),
        Branch(9, 6, 4, "Line", 0.017, 0.092, 0.158, rate_a_mva=250.0, name="Line 6-4"),
    ]
    return PowerSystem(
        name="IEEE 9-Bus System (WSCC)",
        base_mva=100.0,
        frequency_hz=60.0,
        description="Standard WSCC 3-generator, 9-bus system with step-up transformers and 230 kV transmission ring.",
        buses=buses,
        branches=branches,
    )


def create_ieee_14bus_system() -> PowerSystem:
    """Create standard IEEE 14-Bus test system (100 MVA base)."""
    bus_data = [
        (1, "Slack", 138.0, 1.060, 0.0, 232.4, -16.9, 0.0, 0.0, -999, 999, 0.0, 0.0, 10, 25),
        (2, "PV", 138.0, 1.045, 0.0, 40.0, 42.4, 21.7, 12.7, -40, 50, 0.0, 0.0, 28, 15),
        (3, "PV", 138.0, 1.010, 0.0, 0.0, 23.4, 94.2, 19.0, 0, 40, 0.0, 0.0, 62, 15),
        (4, "PQ", 138.0, 1.000, 0.0, 0.0, 0.0, 47.8, -3.9, -999, 999, 0.0, 0.0, 52, 40),
        (5, "PQ", 138.0, 1.000, 0.0, 0.0, 0.0, 7.6, 1.6, -999, 999, 0.0, 0.0, 28, 42),
        (6, "PV", 13.8, 1.070, 0.0, 0.0, 12.2, 11.2, 7.5, -6, 24, 0.0, 0.0, 28, 68),
        (7, "PQ", 13.8, 1.000, 0.0, 0.0, 0.0, 0.0, 0.0, -999, 999, 0.0, 0.0, 65, 58),
        (8, "PV", 18.0, 1.090, 0.0, 0.0, 17.4, 0.0, 0.0, -6, 24, 0.0, 0.0, 88, 58),
        (9, "PQ", 13.8, 1.000, 0.0, 0.0, 0.0, 29.5, 16.6, -999, 999, 0.0, 19.0, 65, 75),
        (10, "PQ", 13.8, 1.000, 0.0, 0.0, 0.0, 9.0, 5.8, -999, 999, 0.0, 0.0, 52, 85),
        (11, "PQ", 13.8, 1.000, 0.0, 0.0, 0.0, 3.5, 1.8, -999, 999, 0.0, 0.0, 38, 85),
        (12, "PQ", 13.8, 1.000, 0.0, 0.0, 0.0, 6.1, 1.6, -999, 999, 0.0, 0.0, 18, 88),
        (13, "PQ", 13.8, 1.000, 0.0, 0.0, 0.0, 13.5, 5.8, -999, 999, 0.0, 0.0, 38, 92),
        (14, "PQ", 13.8, 1.000, 0.0, 0.0, 0.0, 14.9, 5.0, -999, 999, 0.0, 0.0, 78, 88),
    ]
    buses = [
        Bus(
            bus_id=bid,
            name=f"Bus {bid}",
            bus_type=bt,
            base_kv=kv,
            vm_pu=vm,
            va_deg=va,
            p_gen_mw=pg,
            q_gen_mvar=qg,
            p_load_mw=pl,
            q_load_mvar=ql,
            q_min_mvar=qmin,
            q_max_mvar=qmax,
            g_shunt_mw=gs,
            b_shunt_mvar=bs,
            x_pos=x,
            y_pos=y,
        )
        for bid, bt, kv, vm, va, pg, qg, pl, ql, qmin, qmax, gs, bs, x, y in bus_data
    ]

    branch_data = [
        (1, 2, 0.01938, 0.05917, 0.0528, 1.0),
        (1, 5, 0.05403, 0.22304, 0.0492, 1.0),
        (2, 3, 0.04699, 0.19797, 0.0438, 1.0),
        (2, 4, 0.05811, 0.17632, 0.0340, 1.0),
        (2, 5, 0.05695, 0.17388, 0.0346, 1.0),
        (3, 4, 0.06701, 0.17103, 0.0128, 1.0),
        (4, 5, 0.01335, 0.04211, 0.0, 1.0),
        (4, 7, 0.0, 0.20912, 0.0, 0.978),
        (4, 9, 0.0, 0.55618, 0.0, 0.969),
        (5, 6, 0.0, 0.25202, 0.0, 0.932),
        (6, 11, 0.09498, 0.19890, 0.0, 1.0),
        (6, 12, 0.12291, 0.25581, 0.0, 1.0),
        (6, 13, 0.06615, 0.13027, 0.0, 1.0),
        (7, 8, 0.0, 0.17615, 0.0, 1.0),
        (7, 9, 0.0, 0.11001, 0.0, 1.0),
        (9, 10, 0.03181, 0.08450, 0.0, 1.0),
        (9, 14, 0.12711, 0.27038, 0.0, 1.0),
        (10, 11, 0.08205, 0.19207, 0.0, 1.0),
        (12, 13, 0.22092, 0.19988, 0.0, 1.0),
        (13, 14, 0.17093, 0.34802, 0.0, 1.0),
    ]
    branches = []
    for idx, (u, v, r, x, b, tap) in enumerate(branch_data, start=1):
        is_xfmr = tap != 1.0 or (u, v) in {(7, 8), (7, 9)}
        branches.append(
            Branch(
                branch_id=idx,
                from_bus=u,
                to_bus=v,
                branch_type="Transformer" if is_xfmr else "Line",
                r_pu=r,
                x_pu=x,
                b_total_pu=b,
                tap_ratio=tap,
                winding_config="Yg-Yg" if is_xfmr else "Line",
                rate_a_mva=200.0 if (u == 1 or v == 1) else 120.0,
                name=f"{'T' if is_xfmr else 'L'}{u}-{v}",
            )
        )
    return PowerSystem(
        name="IEEE 14-Bus Test System",
        base_mva=100.0,
        frequency_hz=60.0,
        description="Standard IEEE 14-bus American Electric Power (AEP) benchmark with 5 generators, 20 branches, and tap transformers.",
        buses=buses,
        branches=branches,
    )


def create_ieee_30bus_system() -> PowerSystem:
    """Create standard IEEE 30-Bus test system (Alsac & Stott / MATPOWER case_ieee30, 100 MVA base)."""
    bus_data = [
        (1, "Slack", 132.0, 1.060, 260.2, -16.1, 0.0, 0.0, -999, 999, 0.0, 0.0),
        (2, "PV", 132.0, 1.043, 40.0, 50.0, 21.7, 12.7, -40, 50, 0.0, 0.0),
        (3, "PQ", 132.0, 1.000, 0.0, 0.0, 2.4, 1.2, -999, 999, 0.0, 0.0),
        (4, "PQ", 132.0, 1.000, 0.0, 0.0, 7.6, 1.6, -999, 999, 0.0, 0.0),
        (5, "PV", 132.0, 1.010, 0.0, 37.0, 94.2, 19.0, -40, 40, 0.0, 0.0),
        (6, "PQ", 132.0, 1.000, 0.0, 0.0, 0.0, 0.0, -999, 999, 0.0, 0.0),
        (7, "PQ", 132.0, 1.000, 0.0, 0.0, 22.8, 10.9, -999, 999, 0.0, 0.0),
        (8, "PV", 132.0, 1.010, 0.0, 37.3, 30.0, 30.0, -10, 40, 0.0, 0.0),
        (9, "PQ", 1.0, 1.000, 0.0, 0.0, 0.0, 0.0, -999, 999, 0.0, 0.0),
        (10, "PQ", 33.0, 1.000, 0.0, 0.0, 5.8, 2.0, -999, 999, 0.0, 19.0),
        (11, "PV", 11.0, 1.082, 0.0, 16.2, 0.0, 0.0, -6, 24, 0.0, 0.0),
        (12, "PQ", 33.0, 1.000, 0.0, 0.0, 11.2, 7.5, -999, 999, 0.0, 0.0),
        (13, "PV", 11.0, 1.071, 0.0, 10.6, 0.0, 0.0, -6, 24, 0.0, 0.0),
        (14, "PQ", 33.0, 1.000, 0.0, 0.0, 6.2, 1.6, -999, 999, 0.0, 0.0),
        (15, "PQ", 33.0, 1.000, 0.0, 0.0, 8.2, 2.5, -999, 999, 0.0, 0.0),
        (16, "PQ", 33.0, 1.000, 0.0, 0.0, 3.5, 1.8, -999, 999, 0.0, 0.0),
        (17, "PQ", 33.0, 1.000, 0.0, 0.0, 9.0, 5.8, -999, 999, 0.0, 0.0),
        (18, "PQ", 33.0, 1.000, 0.0, 0.0, 3.2, 0.9, -999, 999, 0.0, 0.0),
        (19, "PQ", 33.0, 1.000, 0.0, 0.0, 9.5, 3.4, -999, 999, 0.0, 0.0),
        (20, "PQ", 33.0, 1.000, 0.0, 0.0, 2.2, 0.7, -999, 999, 0.0, 0.0),
        (21, "PQ", 33.0, 1.000, 0.0, 0.0, 17.5, 11.2, -999, 999, 0.0, 0.0),
        (22, "PQ", 33.0, 1.000, 0.0, 0.0, 0.0, 0.0, -999, 999, 0.0, 0.0),
        (23, "PQ", 33.0, 1.000, 0.0, 0.0, 3.2, 1.6, -999, 999, 0.0, 0.0),
        (24, "PQ", 33.0, 1.000, 0.0, 0.0, 8.7, 6.7, -999, 999, 0.0, 4.3),
        (25, "PQ", 33.0, 1.000, 0.0, 0.0, 0.0, 0.0, -999, 999, 0.0, 0.0),
        (26, "PQ", 33.0, 1.000, 0.0, 0.0, 3.5, 2.3, -999, 999, 0.0, 0.0),
        (27, "PQ", 33.0, 1.000, 0.0, 0.0, 0.0, 0.0, -999, 999, 0.0, 0.0),
        (28, "PQ", 132.0, 1.000, 0.0, 0.0, 0.0, 0.0, -999, 999, 0.0, 0.0),
        (29, "PQ", 33.0, 1.000, 0.0, 0.0, 2.4, 0.9, -999, 999, 0.0, 0.0),
        (30, "PQ", 33.0, 1.000, 0.0, 0.0, 10.6, 1.9, -999, 999, 0.0, 0.0),
    ]
    coords = {
        1: (8, 50), 2: (22, 22), 3: (20, 72), 4: (34, 65), 5: (42, 16),
        6: (48, 45), 7: (54, 24), 8: (68, 22), 9: (46, 62), 10: (56, 72),
        11: (46, 78), 12: (28, 86), 13: (15, 88), 14: (26, 95), 15: (40, 92),
        16: (42, 82), 17: (54, 84), 18: (50, 95), 19: (64, 92), 20: (66, 82),
        21: (68, 70), 22: (74, 76), 23: (60, 62), 24: (78, 60), 25: (82, 48),
        26: (92, 48), 27: (80, 34), 28: (72, 36), 29: (92, 28), 30: (92, 16),
    }
    buses = []
    for bid, bt, kv, vm, pg, qg, pl, ql, qmin, qmax, gs, bs in bus_data:
        x, y = coords[bid]
        buses.append(
            Bus(
                bus_id=bid,
                name=f"Bus {bid}",
                bus_type=bt,
                base_kv=kv if kv > 1.0 else 33.0,
                vm_pu=vm,
                va_deg=0.0,
                p_gen_mw=pg,
                q_gen_mvar=qg,
                p_load_mw=pl,
                q_load_mvar=ql,
                q_min_mvar=qmin,
                q_max_mvar=qmax,
                g_shunt_mw=gs,
                b_shunt_mvar=bs,
                x_pos=float(x),
                y_pos=float(y),
            )
        )

    branch_data = [
        (1, 2, 0.0192, 0.0575, 0.0528, 130.0, 1.0),
        (1, 3, 0.0452, 0.1852, 0.0408, 130.0, 1.0),
        (2, 4, 0.0570, 0.1737, 0.0368, 65.0, 1.0),
        (3, 4, 0.0132, 0.0379, 0.0084, 130.0, 1.0),
        (2, 5, 0.0472, 0.1983, 0.0418, 130.0, 1.0),
        (2, 6, 0.0581, 0.1763, 0.0374, 65.0, 1.0),
        (4, 6, 0.0119, 0.0414, 0.0090, 90.0, 1.0),
        (5, 7, 0.0460, 0.1160, 0.0204, 70.0, 1.0),
        (6, 7, 0.0267, 0.0820, 0.0170, 130.0, 1.0),
        (6, 8, 0.0120, 0.0420, 0.0090, 32.0, 1.0),
        (6, 9, 0.0, 0.2080, 0.0, 65.0, 0.978),
        (6, 10, 0.0, 0.5560, 0.0, 32.0, 0.969),
        (9, 11, 0.0, 0.2080, 0.0, 65.0, 1.0),
        (9, 10, 0.0, 0.1100, 0.0, 65.0, 1.0),
        (4, 12, 0.0, 0.2560, 0.0, 65.0, 0.932),
        (12, 13, 0.0, 0.1400, 0.0, 65.0, 1.0),
        (12, 14, 0.1231, 0.2559, 0.0, 32.0, 1.0),
        (12, 15, 0.0662, 0.1304, 0.0, 32.0, 1.0),
        (12, 16, 0.0945, 0.1987, 0.0, 32.0, 1.0),
        (14, 15, 0.2210, 0.1997, 0.0, 16.0, 1.0),
        (16, 17, 0.0824, 0.1923, 0.0, 16.0, 1.0),
        (15, 18, 0.1073, 0.2185, 0.0, 16.0, 1.0),
        (18, 19, 0.0639, 0.1292, 0.0, 16.0, 1.0),
        (19, 20, 0.0340, 0.0680, 0.0, 32.0, 1.0),
        (10, 20, 0.0936, 0.2090, 0.0, 32.0, 1.0),
        (10, 17, 0.0324, 0.0845, 0.0, 32.0, 1.0),
        (10, 21, 0.0348, 0.0749, 0.0, 32.0, 1.0),
        (10, 22, 0.0727, 0.1499, 0.0, 32.0, 1.0),
        (21, 22, 0.0116, 0.0236, 0.0, 32.0, 1.0),
        (15, 23, 0.1000, 0.2020, 0.0, 16.0, 1.0),
        (22, 24, 0.1150, 0.1790, 0.0, 16.0, 1.0),
        (23, 24, 0.1320, 0.2700, 0.0, 16.0, 1.0),
        (24, 25, 0.1885, 0.3292, 0.0, 16.0, 1.0),
        (25, 26, 0.2544, 0.3800, 0.0, 16.0, 1.0),
        (25, 27, 0.1093, 0.2087, 0.0, 16.0, 1.0),
        (28, 27, 0.0, 0.3960, 0.0, 65.0, 0.968),
        (27, 29, 0.2198, 0.4153, 0.0, 16.0, 1.0),
        (27, 30, 0.3202, 0.6027, 0.0, 16.0, 1.0),
        (29, 30, 0.2399, 0.4533, 0.0, 16.0, 1.0),
        (8, 28, 0.0636, 0.2000, 0.0428, 32.0, 1.0),
        (6, 28, 0.0169, 0.0599, 0.0130, 32.0, 1.0),
    ]
    branches = []
    for idx, (u, v, r, x, b, rate, tap) in enumerate(branch_data, start=1):
        is_xfmr = tap != 1.0 or (u, v) in {(9, 11), (9, 10), (12, 13)}
        branches.append(
            Branch(
                branch_id=idx,
                from_bus=u,
                to_bus=v,
                branch_type="Transformer" if is_xfmr else "Line",
                r_pu=r,
                x_pu=x,
                b_total_pu=b,
                tap_ratio=tap,
                winding_config="Yg-Yg" if is_xfmr else "Line",
                rate_a_mva=rate,
                name=f"{'T' if is_xfmr else 'L'}{u}-{v}",
            )
        )
    return PowerSystem(
        name="IEEE 30-Bus Test System",
        base_mva=100.0,
        frequency_hz=60.0,
        description="Standard IEEE 30-bus benchmark (Alsac & Stott) with 6 generators, 41 branches, 4 tap transformers, and shunt compensation.",
        buses=buses,
        branches=branches,
    )


def generate_n_bus_system(
    n_buses: int,
    topology: str = "Meshed Transmission",
    base_kv: float = 138.0,
    base_mva: float = 100.0,
    seed: int = 42,
) -> PowerSystem:
    """Parametrically design a valid, realistic N-bus system for any N in [3, 30].

    Topologies:
        - "Meshed Transmission": Ring + cross-tie chords, 1 Slack + scaled PV buses.
        - "Radial Feeder": Tree-structured distribution/sub-transmission with optional lateral branches.
        - "Multi-Voltage Grid": High-voltage backbone with step-down transformers to load buses.
    """
    if not (3 <= n_buses <= 30):
        raise ValueError("n_buses must be between 3 and 30 inclusive.")

    rng = np.random.default_rng(seed)
    n_pv = max(1, round((n_buses - 1) / 5))
    if n_buses == 3:
        n_pv = 1

    pv_step = max(2, n_buses // (n_pv + 1))
    pv_ids = set()
    cur = 2
    while len(pv_ids) < n_pv and cur <= n_buses:
        pv_ids.add(cur)
        cur += pv_step

    buses: list[Bus] = []
    for i in range(1, n_buses + 1):
        angle = 2.0 * math.pi * (i - 1) / n_buses
        radius = 36.0 if n_buses <= 14 else 40.0
        x_pos = 50.0 + radius * math.cos(angle)
        y_pos = 50.0 + radius * math.sin(angle)

        if i == 1:
            btype = "Slack"
            vm = 1.05
            p_gen = 0.0
            p_load = 0.0
            q_load = 0.0
            kv = base_kv
        elif i in pv_ids:
            btype = "PV"
            vm = round(float(rng.uniform(1.02, 1.04)), 3)
            p_gen = round(float(rng.uniform(35.0, 85.0)), 1)
            p_load = round(float(rng.uniform(5.0, 20.0)), 1)
            q_load = round(0.4 * p_load, 1)
            kv = base_kv
        else:
            btype = "PQ"
            vm = 1.0
            p_gen = 0.0
            if topology == "Radial Feeder":
                scale = max(0.25, min(1.0, 10.0 / n_buses))
                p_load = round(float(rng.uniform(8.0, 22.0) * scale), 2)
            else:
                p_load = round(float(rng.uniform(15.0, 45.0) * max(0.4, min(1.0, 15.0 / n_buses))), 2)
            q_load = round(float(p_load * rng.uniform(0.25, 0.45)), 2)
            kv = base_kv * 0.25 if (topology == "Multi-Voltage Grid" and i > max(3, n_buses // 2)) else base_kv
            kv = round(kv, 1)

        buses.append(
            Bus(
                bus_id=i,
                name=f"Bus {i} ({btype})",
                bus_type=btype,
                base_kv=kv,
                vm_pu=vm,
                va_deg=0.0,
                p_gen_mw=p_gen,
                q_gen_mvar=0.0,
                p_load_mw=p_load,
                q_load_mvar=q_load,
                q_min_mvar=-150.0 if btype == "PV" else -9999.0,
                q_max_mvar=200.0 if btype == "PV" else 9999.0,
                x_pos=round(x_pos, 2),
                y_pos=round(y_pos, 2),
            )
        )

    branches: list[Branch] = []
    edges_seen: set[tuple[int, int]] = set()

    def add_branch(u: int, v: int, is_xfmr: bool = False) -> None:
        key = (min(u, v), max(u, v))
        if u == v or key in edges_seen:
            return
        edges_seen.add(key)
        bid = len(branches) + 1
        if is_xfmr:
            r = round(float(rng.uniform(0.002, 0.008)), 4)
            x = round(float(rng.uniform(0.05, 0.12)), 4)
            branches.append(
                Branch(
                    branch_id=bid,
                    from_bus=u,
                    to_bus=v,
                    branch_type="Transformer",
                    r_pu=r,
                    x_pu=x,
                    b_total_pu=0.0,
                    tap_ratio=1.0,
                    winding_config="Yg-D",
                    rate_a_mva=200.0,
                    name=f"T{u}-{v}",
                )
            )
        else:
            x = round(float(rng.uniform(0.025, 0.075) if topology == "Radial Feeder" else rng.uniform(0.05, 0.14)), 4)
            r = round(x * float(rng.uniform(0.22, 0.35)), 4)
            b = round(float(rng.uniform(0.01, 0.05)), 4)
            branches.append(
                Branch(
                    branch_id=bid,
                    from_bus=u,
                    to_bus=v,
                    branch_type="Line",
                    r_pu=r,
                    x_pu=x,
                    b_total_pu=b,
                    rate_a_mva=220.0,
                    length_km=round(x * 400.0, 1),
                    name=f"L{u}-{v}",
                )
            )

    if topology == "Radial Feeder":
        for i in range(2, n_buses + 1):
            parent = 1 if i <= 3 else max(1, (i - 1) // 2)
            add_branch(parent, i)
    elif topology == "Multi-Voltage Grid":
        hv_cutoff = max(3, n_buses // 2)
        for i in range(1, hv_cutoff):
            add_branch(i, i + 1)
        if hv_cutoff >= 3:
            add_branch(hv_cutoff, 1)
        for j in range(hv_cutoff + 1, n_buses + 1):
            hv_parent = ((j - hv_cutoff - 1) % hv_cutoff) + 1
            add_branch(hv_parent, j, is_xfmr=True)
        for j in range(hv_cutoff + 1, n_buses, 2):
            add_branch(j, j + 1)
    else:
        for i in range(1, n_buses):
            add_branch(i, i + 1)
        add_branch(n_buses, 1)
        stride = max(2, n_buses // 4)
        for i in range(1, n_buses + 1, max(2, n_buses // 6)):
            target = ((i - 1 + stride) % n_buses) + 1
            if abs(i - target) > 1 and not (i == 1 and target == n_buses):
                add_branch(i, target)

    return PowerSystem(
        name=f"Custom {n_buses}-Bus {topology}",
        base_mva=base_mva,
        frequency_hz=60.0,
        description=f"Parametrically designed {n_buses}-bus {topology.lower()} system ({len(branches)} branches).",
        buses=buses,
        branches=branches,
    )


PRESET_LOADERS = {
    "3-Bus Research & ETAP Benchmark": create_3bus_research_system,
    "5-Bus Classic (Stagg & El-Abiad)": create_ieee_5bus_system,
    "IEEE 9-Bus (WSCC 3-Machine)": create_ieee_9bus_system,
    "IEEE 14-Bus Test System": create_ieee_14bus_system,
    "IEEE 30-Bus Test System": create_ieee_30bus_system,
}
