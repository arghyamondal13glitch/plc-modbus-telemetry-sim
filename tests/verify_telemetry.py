"""Automated V&V tests for the PLC/MODBUS telemetry simulator."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from run_sim import run_scenario
from telemetry_core import (
    ALARM_HIGH_TEMP,
    ALARM_LOW_LEVEL,
    ALARM_SENSOR_FAULT,
    HoldingRegisterBank,
    ProcessTelemetrySimulator,
    REG_ALARM_CODE,
    REG_INTERLOCK_OK,
    REG_PUMP_ACTUAL,
)


def run_tests() -> int:
    checks: list[tuple[str, bool, str]] = []

    def record(tid: str, ok: bool, msg: str) -> None:
        checks.append((tid, ok, msg))
        print(f"[{'PASS' if ok else 'FAIL'}] {tid}: {msg}")

    # T1: Holding register bounds validation
    bank = HoldingRegisterBank(size=8)
    bank.write(0, 65535)
    bad_caught = False
    try:
        bank.write(0, 70000)
    except ValueError:
        bad_caught = True
    record("T1", bank.read(0) == 65535 and bad_caught, "uint16 write & overflow rejection")

    # T2: Over-temperature interlock trips pump
    sim = ProcessTelemetrySimulator()
    sim.heater_override = True
    tripped = False
    for _ in range(30):
        st = sim.step()
        if st["alarm_code"] & ALARM_HIGH_TEMP:
            tripped = (st["pump_actual"] == 0 and sim.bank.read(REG_INTERLOCK_OK) == 0)
            break
    record("T2", tripped, "over-temperature trips alarm and forces pump OFF")

    # T3: Low-level dry-run interlock trips pump
    sim2 = ProcessTelemetrySimulator()
    sim2.drain_override = True
    ll_tripped = False
    for _ in range(25):
        st = sim2.step()
        if st["alarm_code"] & ALARM_LOW_LEVEL:
            ll_tripped = (sim2.bank.read(REG_PUMP_ACTUAL) == 0)
            break
    record("T3", ll_tripped, "low-level dry-run protection forces pump OFF")

    # T4: Sensor fault detection & clearance
    sim3 = ProcessTelemetrySimulator()
    sim3.sensor_fault = True
    s_bad = sim3.step()
    sim3.sensor_fault = False
    s_ok = sim3.step()
    record(
        "T4",
        bool(s_bad["alarm_code"] & ALARM_SENSOR_FAULT) and not (s_ok["alarm_code"] & ALARM_SENSOR_FAULT),
        "sensor fault asserted and cleared cleanly",
    )

    # T5: End-to-end scenario exports PNG + CSV
    with tempfile.TemporaryDirectory() as tmp:
        out = run_scenario(Path(tmp))
        ok_files = (out / "telemetry_trace.png").exists() and (out / "alarm_event_log.csv").exists()
        record("T5", ok_files, "exported telemetry_trace.png and alarm_event_log.csv")

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"\nSummary: {passed}/{len(checks)} telemetry V&V tests passed.")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(run_tests())
