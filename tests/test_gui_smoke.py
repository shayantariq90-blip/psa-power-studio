"""Headless/Tkinter smoke tests for PSA Power Studio GUI."""

import tkinter as tk
import pytest

from psa_engine.benchmarks import generate_n_bus_system
from psa_gui.app import PSAPowerStudioApp


def test_gui_startup_solve_and_30bus_switch() -> None:
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Tk display unavailable: {exc}")

    root.withdraw()
    try:
        app = PSAPowerStudioApp(root)
        assert len(app.system.buses) == 3
        assert app.pf_result is not None and app.pf_result.converged

        # Switch to 30-bus preset and run power flow, fault, and N-1 screening
        app.preset_var.set("IEEE 30-Bus Test System")
        app._on_preset_selected()
        assert len(app.system.buses) == 30
        assert app.pf_result is not None and app.pf_result.converged

        app.sc_bus_var.set(30)
        app.sc_type_var.set("SLG")
        app.run_fault_study()
        assert app.fault_result is not None

        app.run_contingency_study()
        assert app.contingency_result is not None
        assert app.contingency_result.total_contingencies == 41

        # Test parametric 12-bus design update
        app.system = generate_n_bus_system(12, "Multi-Voltage Grid")
        app.refresh_network_tables()
        app.run_power_flow()
        assert app.pf_result.converged
    finally:
        root.destroy()
