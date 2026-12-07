"""Tests for ETAP DataX CSV bundle, IEEE CDF export, and JSON round-trip."""

from pathlib import Path

from psa_engine.benchmarks import create_3bus_research_system, create_ieee_14bus_system
from psa_engine.etap_io import (
    export_etap_datax_bundle,
    export_ieee_cdf,
    import_etap_datax_bundle,
    load_project_json,
    save_project_json,
)
from psa_engine.power_flow import solve_newton_raphson


def test_etap_datax_round_trip(tmp_path: Path) -> None:
    for sys in (create_3bus_research_system(), create_ieee_14bus_system()):
        out_dir = tmp_path / sys.name.replace(" ", "_")
        files = export_etap_datax_bundle(sys, out_dir)
        assert len(files) == 6

        reloaded = import_etap_datax_bundle(out_dir)
        pf_orig = solve_newton_raphson(sys)
        pf_new = solve_newton_raphson(reloaded)

        assert pf_new.converged
        assert (pf_orig.bus_results["V (pu)"] - pf_new.bus_results["V (pu)"]).abs().max() < 1e-4
        assert abs(pf_orig.total_loss_mw - pf_new.total_loss_mw) < 1e-2


def test_ieee_cdf_and_json_export(tmp_path: Path) -> None:
    sys = create_3bus_research_system()
    cdf_path = export_ieee_cdf(sys, tmp_path / "3bus.cdf")
    text = cdf_path.read_text(encoding="utf-8")
    assert "BUS DATA FOLLOWS" in text
    assert "BRANCH DATA FOLLOWS" in text
    assert "END OF DATA" in text

    json_path = save_project_json(sys, tmp_path / "3bus.json")
    loaded = load_project_json(json_path)
    assert len(loaded.buses) == 3
    assert len(loaded.branches) == 3
