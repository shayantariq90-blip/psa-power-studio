"""Standalone research verification script for the 3-Bus System (Power Flow, Faults, ETAP Templates)."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from psa_engine._env import bootstrap_environment

bootstrap_environment(Path(__file__).resolve().parents[1])

import numpy as np

from psa_engine.benchmarks import create_3bus_research_system
from psa_engine.etap_io import export_etap_datax_bundle, export_ieee_cdf
from psa_engine.power_flow import (
    solve_dc_power_flow,
    solve_fast_decoupled,
    solve_gauss_seidel,
    solve_newton_raphson,
)
from psa_engine.short_circuit import solve_fault
from psa_engine.ybus import build_sequence_ybus, build_ybus


def main() -> None:
    system = create_3bus_research_system()
    ybus = build_ybus(system)

    print("=== 1. SYSTEM Y_bus (pu on 100 MVA, 138 kV base) ===")
    for i in range(3):
        row_str = "  ".join(f"{ybus[i, j].real:+9.4f}{ybus[i, j].imag:+9.4f}j" for j in range(3))
        print(f"Row {i+1}: {row_str}")

    nr = solve_newton_raphson(system, tol=1e-10)
    print("\n=== 2. ITERATION 0 MISMATCH & ANALYTICAL JACOBIAN ===")
    print("Initial Mismatch [dP2, dP3, dQ3]^T =", np.round(nr.initial_mismatch_vector, 6))
    print("Jacobian J^(0) labels:", nr.jacobian_labels)
    print(np.round(nr.first_jacobian, 6))
    dx0 = np.linalg.solve(nr.first_jacobian, nr.initial_mismatch_vector)
    print("Iteration 0 update [dd2(rad), dd3(rad), dV3(pu)]^T =", np.round(dx0, 6))

    print("\n=== 3. CONVERGENCE TRACE ===")
    for rec in nr.iteration_history:
        print(
            f"Iter {rec.iteration}: max_mism={rec.max_mismatch_pu:.3e} pu | "
            f"V={np.round(rec.vm_pu, 6)} | deg={np.round(rec.va_deg, 4)}"
        )

    print("\n=== 4. FINAL POWER FLOW SOLUTION (NEWTON-RAPHSON) ===")
    print(nr.bus_results.to_string(index=False))
    print()
    print(nr.branch_results.to_string(index=False))
    print(
        f"\nTotals: Gen={nr.total_gen_mw:.4f} MW, {nr.total_gen_mvar:.4f} MVAR | "
        f"Load={nr.total_load_mw:.4f} MW, {nr.total_load_mvar:.4f} MVAR | "
        f"Loss={nr.total_loss_mw:.5f} MW, {nr.total_loss_mvar:.5f} MVAR"
    )

    gs = solve_gauss_seidel(system, tol=1e-8)
    fd = solve_fast_decoupled(system, tol=1e-8)
    dc = solve_dc_power_flow(system)
    print(
        f"\nSolver Comparison: NR={nr.iterations} it | FDLF={fd.iterations} it | "
        f"GS={gs.iterations} it | DC max angle err="
        f"{np.max(np.abs(nr.bus_results['Angle (deg)'] - dc.bus_results['Angle (deg)'])):.3f} deg"
    )

    print("\n=== 5. SYMMETRICAL COMPONENTS SHORT-CIRCUIT @ BUS 3 ===")
    y1 = build_sequence_ybus(system, 1)
    y0 = build_sequence_ybus(system, 0)
    print("Z1_diag =", np.round(np.diag(np.linalg.inv(y1)), 5))
    print("Z0_diag =", np.round(np.diag(np.linalg.inv(y0)), 5))
    for ftype in ("3P", "SLG", "LL", "DLG"):
        sc = solve_fault(system, fault_bus_id=3, fault_type=ftype)  # type: ignore[arg-type]
        print(
            f"  {ftype:3s}: I_max = {sc.i_fault_max_ka:.4f} kA ({sc.i_fault_max_pu:.4f} pu) | "
            f"Fault MVA = {sc.fault_mva:.2f} MVA | Z1={sc.z1_thevenin:.4f} Z0={sc.z0_thevenin:.4f}"
        )

    # Export pre-built ETAP DataX CSV templates & IEEE CDF
    root = Path(__file__).resolve().parents[1]
    tmpl_dir = root / "etap_project" / "templates" / "3bus"
    export_etap_datax_bundle(system, tmpl_dir)
    export_ieee_cdf(system, tmpl_dir / "3bus_benchmark.cdf")
    print(f"\nExported 3-bus ETAP DataX templates & IEEE CDF to: {tmpl_dir}")


if __name__ == "__main__":
    main()
