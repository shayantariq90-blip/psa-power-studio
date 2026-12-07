# PSA Power Studio — 3-to-30 Bus Power System Analysis (Python & ETAP Suite)

A complete, researcher-grade Power System Analysis (PSA) platform combining **first-principles Python numerical solvers**, an **ETAP DataX / IEEE CDF interoperability bridge**, a **professional Tkinter + Matplotlib desktop GUI** capable of designing and analyzing **3-to-30 bus networks**, and **full mathematical derivations**.

---

## Key Capabilities

- **3-Bus Research & ETAP Benchmark**: Exact 138 kV / 100 MVA looped 3-bus system with rational $Y_{\text{bus}}$ entries for step-by-step hand verification and 1:1 ETAP cross-checking.
- **Built-In Standard Benchmarks**:
  - 3-Bus Research & ETAP Benchmark
  - 5-Bus Classic (Stagg & El-Abiad)
  - IEEE 9-Bus (WSCC 3-Machine)
  - IEEE 14-Bus Test System
  - IEEE 30-Bus Test System
- **Parametric 3-to-30 Bus Designer**: Interactively create, edit, add, or remove buses (3 to 30) and lines/transformers, or parametrically generate `Meshed Transmission`, `Radial Feeder`, and `Multi-Voltage Grid` networks.
- **Numerical Solvers**:
  - Polar **Newton-Raphson** (exact analytical Jacobian $J_1, J_2, J_3, J_4$, convergence trace, optional PV $Q$-limit enforcement)
  - Accelerated **Gauss-Seidel**
  - Stott–Alsac **Fast Decoupled Load Flow (XB)**
  - Linearized **DC Power Flow**
- **Short-Circuit & Contingency Studies**:
  - $Z_{\text{bus}}$ Symmetrical Components Fault Solver (**3P, SLG, LL, DLG**) with winding-aware zero-sequence networks (`Yg-Yg`, `Yg-D`, `D-Yg`, `D-D`)
  - Full AC **N-1 Contingency Screening** with voltage and thermal overload flags
- **ETAP Interoperability**:
  - Export/import ETAP DataX CSV bundles with automatic Ohm/Amp/MVA/$X/R$ conversions
  - Export standard **IEEE Common Data Format (`.cdf`)**

---

## Quick Start

### 1. Launch the Professional GUI
```powershell
.\run_psa_gui.bat
```
Or directly with Python:
```powershell
python main.py
```

### 2. Run Headless CLI Analysis & ETAP Export
```powershell
python main.py --cli --buses 3 --export-etap etap_project/templates/3bus
python main.py --cli --buses 30
```

### 3. Run Standalone 3-Bus Mathematical Proof Script
```powershell
python scripts/verify_3bus_math.py
```

### 4. Run Automated Test Suite
```powershell
pytest -v
```

---

## Project Structure

- `main.py` — GUI & CLI entry point
- `psa_engine/` — Core PSA mathematical models, $Y_{\text{bus}}$, AC/DC power flow, symmetrical-component faults, N-1 contingency, IEEE benchmarks, and ETAP I/O
- `psa_gui/` — Professional Tkinter + Matplotlib workstation with interactive drag-and-drop Single-Line Diagram and live Jacobian/Math Inspector
- `docs/MATHEMATICAL_FORMULATION.md` — Full mathematical derivations and worked 3-bus numerical proof
- `etap_project/ETAP_3Bus_Design_Guide.md` — Step-by-step ETAP modeling, DataX schema, and verification benchmark
- `tests/` — Comprehensive `pytest` suite covering solvers, faults, ETAP round-trip I/O, 3–30 bus scaling, and GUI smoke tests
