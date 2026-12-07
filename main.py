"""Entry point for PSA Power Studio (GUI and CLI Research Runner)."""

from __future__ import annotations

import argparse
from pathlib import Path

from psa_engine._env import bootstrap_environment

bootstrap_environment(Path(__file__).resolve().parent)

from psa_engine.benchmarks import PRESET_LOADERS, create_3bus_research_system, generate_n_bus_system
from psa_engine.etap_io import export_etap_datax_bundle, export_ieee_cdf
from psa_engine.power_flow import solve_newton_raphson
from psa_engine.short_circuit import solve_fault


def main() -> None:
    parser = argparse.ArgumentParser(
        description="PSA Power Studio: 3-to-30 Bus Power System Analysis (Python & ETAP)"
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run headless CLI power flow + fault + ETAP export instead of launching GUI.",
    )
    parser.add_argument(
        "--buses",
        type=int,
        default=3,
        help="Number of buses for CLI mode (3 uses the 3-bus benchmark; 4..30 generates N-bus network).",
    )
    parser.add_argument(
        "--export-etap",
        type=str,
        default="",
        help="Optional directory to export ETAP DataX CSV files in CLI mode.",
    )
    args = parser.parse_args()

    if args.cli:
        if args.buses == 3:
            system = create_3bus_research_system()
        elif args.buses == 5:
            system = PRESET_LOADERS["5-Bus Classic (Stagg & El-Abiad)"]()
        elif args.buses == 9:
            system = PRESET_LOADERS["IEEE 9-Bus (WSCC 3-Machine)"]()
        elif args.buses == 14:
            system = PRESET_LOADERS["IEEE 14-Bus Test System"]()
        elif args.buses == 30:
            system = PRESET_LOADERS["IEEE 30-Bus Test System"]()
        else:
            system = generate_n_bus_system(args.buses)

        pf = solve_newton_raphson(system)
        print(f"=== {system.name} ({pf.method}) ===")
        print(f"Converged: {pf.converged} in {pf.iterations} iterations ({pf.elapsed_ms:.2f} ms)")
        print(pf.bus_results.to_string(index=False))
        print()
        print(pf.branch_results.to_string(index=False))

        last_bus = system.sorted_buses()[-1].bus_id
        sc = solve_fault(system, fault_bus_id=last_bus, fault_type="3P")
        print(
            f"\n3-Phase Fault @ Bus {last_bus}: I_sc = {sc.i_fault_max_ka:.3f} kA "
            f"({sc.fault_mva:.2f} MVA), Z1 = {sc.z1_thevenin:.4f} pu"
        )

        if args.export_etap:
            out_dir = Path(args.export_etap)
            export_etap_datax_bundle(system, out_dir)
            export_ieee_cdf(system, out_dir / f"{args.buses}bus_ieee.cdf")
            print(f"Exported ETAP DataX CSVs and IEEE CDF to: {out_dir.resolve()}")
    else:
        from psa_gui.app import launch_gui

        launch_gui()


if __name__ == "__main__":
    main()
