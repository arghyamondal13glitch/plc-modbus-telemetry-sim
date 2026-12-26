# PLC / MODBUS Telemetry Simulator & HMI Dashboard

A hardware-free Python simulator modeling a **PLC-style holding-register bank, thermal/level process loop, alarm & interlock state machine, fault injection, CSV event logging, and Tkinter HMI dashboard** — with an automated V&V verification suite.

> **Purpose:** Demonstrates industrial instrumentation, PLC/SCADA/HMI/MODBUS concepts, safety interlock logic, and deterministic Verification & Validation (V&V) testing without requiring physical hardware.

---

## Key Features

- **Register-Bank Abstraction (`telemetry_core.py`):** In-memory 16-bit holding-register mirror (`temperature`, `tank_level`, `pump_cmd`, `interlock_ok`, `alarm_code`) with range validation and scaled engineering-unit conversion (optional real loopback via `pymodbus` when installed).
- **Deterministic Process Plant & Safety Interlocks:** Simulates heating/cooling and fill/drain dynamics with automatic **over-temperature trip**, **low-level dry-run pump interlock**, and **sensor out-of-range fault injection**.
- **Interactive HMI Dashboard (`hmi_dashboard.py`):** Desktop Tkinter operator panel displaying live process values, alarm indicator banner, manual pump toggle, fault injection buttons, and event log table.
- **Headless Simulation & Plot (`run_sim.py`):** Runs a repeatable normal → high-temp fault → low-level interlock → recovery scenario, saving `telemetry_trace.png` and `alarm_event_log.csv` in `outputs/`.
- **Automated V&V Suite (`tests/verify_telemetry.py`):** Verifies register bounds, engineering-unit scaling, over-temperature trip, dry-run interlock override, fault clearance, and CSV log export.

---

## Quick Start

```bash
pip install -r requirements.txt
python run_sim.py
python hmi_dashboard.py
python tests/verify_telemetry.py
```

---

## Author

**Arghya Mondal** — Electrical & Laser Technology Engineer  
[LinkedIn](https://www.linkedin.com/in/arghyamonelecengg) · arghyamondal13@gmail.com
