# Contributing to PSA Power Studio

Contributions are welcome for power system solvers, ETAP DataX / IEEE CDF interoperability, benchmark cases, and GUI enhancements.

## Development Setup

```bash
git clone https://github.com/shayantariq90-blip/psa-power-studio.git
cd psa-power-studio
pip install -r requirements.txt
pytest -v
```

## Running Verification Checks

- Run all unit, solver, fault, ETAP round-trip, and GUI tests:
  ```bash
  pytest -v
  ```
- Verify the 3-bus analytical derivation:
  ```bash
  python scripts/verify_3bus_math.py
  ```
