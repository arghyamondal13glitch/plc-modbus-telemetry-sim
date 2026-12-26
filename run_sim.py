"""Headless simulation runner producing telemetry plots and alarm CSV logs."""

from __future__ import annotations

import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from telemetry_core import ProcessTelemetrySimulator


def run_scenario(output_dir: Path | None = None) -> Path:
    out = output_dir or (Path(__file__).resolve().parent / "outputs")
    out.mkdir(parents=True, exist_ok=True)

    sim = ProcessTelemetrySimulator()
    history: list[dict[str, float | int | bool]] = []

    for s in range(1, 101):
        # Deterministic fault-injection timeline
        sim.heater_override = 15 <= s <= 32
        sim.drain_override = 55 <= s <= 70
        sim.sensor_fault = 82 <= s <= 86
        history.append(sim.step())

    steps = [h["step"] for h in history]
    temps = [min(float(h["temp_c"]), 160.0) for h in history]  # cap display for sensor fault
    levels = [float(h["level_pct"]) for h in history]
    pumps = [int(h["pump_actual"]) for h in history]

    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(9.2, 7.0), sharex=True, constrained_layout=True)
    ax1.plot(steps, temps, color="#c0392b", linewidth=1.8, label="Temperature (°C, capped @160)")
    ax1.axhline(80.0, color="#c0392b", linestyle="--", linewidth=1.0, label="High-temp trip (80°C)")
    ax1.set_ylabel("Temp (°C)")
    ax1.set_title("PLC / MODBUS Telemetry Simulation — Fault Injection & Interlock Response")
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.3)

    ax2.plot(steps, levels, color="#2980b9", linewidth=1.8, label="Tank Level (%)")
    ax2.axhline(15.0, color="#2980b9", linestyle="--", linewidth=1.0, label="Low-level trip (15%)")
    ax2.set_ylabel("Level (%)")
    ax2.legend(loc="lower left")
    ax2.grid(True, alpha=0.3)

    ax3.step(steps, pumps, where="post", color="#16a085", linewidth=2.0, label="Actual Pump State (gated)")
    ax3.set_ylim(-0.15, 1.25)
    ax3.set_yticks([0, 1])
    ax3.set_yticklabels(["OFF", "ON"])
    ax3.set_xlabel("Simulation Step (s)")
    ax3.set_ylabel("Pump")
    ax3.legend(loc="lower left")
    ax3.grid(True, alpha=0.3)

    fig.savefig(out / "telemetry_trace.png", dpi=150)
    plt.close(fig)

    log_path = out / "alarm_event_log.csv"
    with log_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["step", "event", "temp_c", "level_pct", "alarm_code", "pump_actual"])
        for ev in sim.events:
            w.writerow([ev.step, ev.event, ev.temp_c, ev.level_pct, ev.alarm_code, ev.pump_actual])

    print(f"Scenario complete: {len(history)} steps, {len(sim.events)} alarm transitions.")
    for ev in sim.events:
        print(" ", ev)
    return out


if __name__ == "__main__":
    run_scenario()
