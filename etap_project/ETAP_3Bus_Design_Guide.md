# ETAP & Python Co-Design Blueprint (3-Bus Benchmark & 3-to-30 Bus Extension)

> **Note on File Formats**: ETAP stores projects in proprietary binary databases (`.oti` / Jet `.mdb`). Because ETAP is external commercial software, this repository pairs the **verified Python PSA engine & GUI** with **ETAP DataX-compatible CSV spreadsheets**, an **IEEE Common Data Format (`.cdf`) export**, and an exact **ETAP modeling specification** so that every bus, line, transformer, generator, and load matches 1:1 between ETAP and Python.

---

## 1. ETAP Project Standards & Global Settings

Configure your ETAP project (`File -> New Project`) with:
- **Unit System**: Metric (`km`, `°C`) or English — Impedance data below is provided in **both Per-Unit (100 MVA Base) and physical Ohms ($\Omega$)**.
- **Nominal Frequency**: `60 Hz`
- **Standard**: `ANSI` (or `IEC 60909` with $c = 1.00$ to match flat-voltage short-circuit results)
- **Base MVA**: `100.0 MVA`

---

## 2. Exact 3-Bus ETAP Element Schedule

Ready-to-import CSV templates are pre-generated in [templates/3bus/ETAP_Bus_Data.csv](templates/3bus/ETAP_Bus_Data.csv) along with [templates/3bus/3bus_benchmark.cdf](templates/3bus/3bus_benchmark.cdf).

### A. Buses (`AC Bus` Elements)
| ETAP Bus ID | Nominal kV | Bus Type | Initial V (%) | Initial Angle (°) | Operating Limits |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Bus_1` | `138.0 kV` | Swing (Slack) | `105.00%` | `0.0°` | `95% – 105%` |
| `Bus_2` | `138.0 kV` | Voltage Control (PV) | `104.00%` | `0.0°` | `95% – 105%` |
| `Bus_3` | `138.0 kV` | Load (PQ) | `100.00%` | `0.0°` | `95% – 105%` |

### B. Sources (`Power Grid` & `Synchronous Generator`)
| ETAP Element | Connected Bus | Mode | Rated kV | Dispatch | Q Limits | Sequence Reactances (100 MVA Base) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `U1_PowerGrid` | `Bus_1` | Swing | `138.0 kV` | Slack (`105% ∠ 0°`) | Unconstrained | $X_1'' = 0.12,\ X_2 = 0.12,\ X_0 = 0.05\text{ pu}$ (Solidly Grounded) |
| `Gen_2` | `Bus_2` | Voltage Control | `138.0 kV` | `60.0 MW`, `V = 104%` | `Qmin = -80 MVAR`, `Qmax = +120 MVAR` | $X_1'' = 0.18,\ X_2 = 0.18,\ X_0 = 0.06\text{ pu}$ (Solidly Grounded) |

### C. Loads (`Static Load` Elements)
| ETAP Load ID | Connected Bus | Model | Active Power (P) | Reactive Power (Q) | Apparent Power / PF |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Load_3` | `Bus_3` | `100% Constant kVA` | `100.0 MW` | `35.0 MVAR` | `105.948 MVA`, `94.39% PF lagging` |

### D. Branches (`Transmission Line` / `Impedance` Elements)
On $S_{\text{base}} = 100\text{ MVA},\ V_{\text{base}} = 138\text{ kV} \implies Z_{\text{base}} = 190.44\;\Omega,\ Y_{\text{base}} = 5.2510\;\text{mS}$:

| ETAP Branch | From -> To | Length | $R_1$ ($\Omega$ / pu) | $X_1$ ($\Omega$ / pu) | $B_{\text{total}}$ (pu / $\mu\text{S}$) | $R_0 / X_0$ (pu) | Rating |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Line_1_2` | `Bus_1 -> Bus_2` | `30 km` | `3.8088 Ω` (`0.02 pu`) | `11.4264 Ω` (`0.06 pu`) | `0.06 pu` (`315.06 µS`) | `0.05 / 0.18` | `200 MVA` (`836.7 A`) |
| `Line_1_3` | `Bus_1 -> Bus_3` | `120 km` | `15.2352 Ω` (`0.08 pu`) | `45.7056 Ω` (`0.24 pu`) | `0.05 pu` (`262.55 µS`) | `0.20 / 0.72` | `180 MVA` (`753.1 A`) |
| `Line_2_3` | `Bus_2 -> Bus_3` | `90 km` | `11.4264 Ω` (`0.06 pu`) | `34.2792 Ω` (`0.18 pu`) | `0.04 pu` (`210.04 µS`) | `0.15 / 0.54` | `180 MVA` (`753.1 A`) |

> **ETAP Line Parameter Tip**: When entering `Line` elements via **Impedance** tab (instead of conductor geometry), choose **User-Defined Impedance**, set `Units = pu` on `100 MVA, 138 kV` (or `Ohms` using the exact values above), and enter `Y = B_total / 2` per end if ETAP asks for half-line charging susceptance.

---

## 3. ETAP Study Case Settings & Cross-Verification Benchmark

### Load Flow Study Case (`Newton-Raphson`)
1. Method: **Adaptive Newton-Raphson**, Max Iterations = `50`, Precision = `1e-8` (or `0.0001 MVA`).
2. Initial Voltage: `Use Bus Nominal / Scheduled` (or Flat Start).
3. **Expected Verified Results (ETAP vs. Python Tolerance < 0.01%)**:
   - `Bus_1` (Slack): **1.0500 pu (144.90 kV) ∠ 0.000°**, Generation = **44.036 MW, +32.508 MVAR**
   - `Bus_2` (PV): **1.0400 pu (143.52 kV) ∠ +0.208°**, Generation = **60.000 MW, -1.124 MVAR**
   - `Bus_3` (PQ): **0.9722 pu (134.16 kV) ∠ -5.099°**, Load = **100.000 MW, +35.000 MVAR**
   - System Total Losses: **4.036 MW**, **-3.616 MVAR** (net capacitive line charging)

### Short-Circuit Study Case (`Bus_3` Fault, $c = 1.00$, Pre-fault = Flat 1.0 pu vs Load Flow)
- **3-Phase Fault @ `Bus_3`**: `2.304 kA` (`550.79 MVA`)
- **Single Line-to-Ground (SLG) @ `Bus_3`**: `1.759 kA` (`420.42 MVA`)
- **Line-to-Line (LL) @ `Bus_3`**: `1.996 kA` (`477.00 MVA`)
- **Double Line-to-Ground (DLG) @ `Bus_3`**: `2.148 kA` (`513.50 MVA`)

---

## 4. Extending to 3-to-30 Bus Designs via DataX / IEEE CDF

1. Open **PSA Power Studio** (`python main.py`), click **`Design 3-30 Bus...`**, select `N = 3..30` buses and topology (`Meshed Transmission`, `Radial Feeder`, or `Multi-Voltage Grid`), or pick an IEEE benchmark (`5`, `9`, `14`, `30` buses).
2. Click **`File & ETAP -> Export ETAP DataX CSV Bundle...`** or **`Export IEEE Common Data Format (.cdf)...`**.
3. In ETAP:
   - Use **`File -> Data Exchange -> Import -> IEEE CDF`** with the `.cdf` file for automatic SLD + parameter import, **or**
   - Use **ETAP DataX** mapped to `ETAP_Bus_Data.csv`, `ETAP_PowerGrid_And_Generators.csv`, `ETAP_Static_Loads.csv`, `ETAP_Transmission_Lines.csv`, and `ETAP_TwoWinding_Transformers.csv`.
