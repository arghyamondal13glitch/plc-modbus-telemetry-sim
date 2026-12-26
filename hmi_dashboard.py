"""Tkinter HMI-style operator dashboard for the PLC/MODBUS telemetry simulator."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from telemetry_core import ProcessTelemetrySimulator


class TelemetryHMIDashboard:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PLC / MODBUS Telemetry HMI Simulator")
        self.root.geometry("560x400")
        self.sim = ProcessTelemetrySimulator()

        self.temp_var = tk.StringVar(value="-- °C")
        self.level_var = tk.StringVar(value="-- %")
        self.pump_var = tk.StringVar(value="OFF")
        self.alarm_var = tk.StringVar(value="SYSTEM HEALTHY")

        self.pump_req = tk.BooleanVar(value=True)
        self.heater_flt = tk.BooleanVar(value=False)
        self.drain_flt = tk.BooleanVar(value=False)
        self.sensor_flt = tk.BooleanVar(value=False)

        self._build_ui()
        self._tick()

    def _build_ui(self) -> None:
        banner = tk.Label(self.root, textvariable=self.alarm_var, font=("Helvetica", 13, "bold"), bg="#16a085", fg="white", pady=8)
        banner.pack(fill=tk.X)
        self.banner = banner

        readout = ttk.LabelFrame(self.root, text="Live Holding Registers", padding=12)
        readout.pack(fill=tk.X, padx=12, pady=10)
        ttk.Label(readout, text="Temperature:").grid(row=0, column=0, sticky=tk.W, padx=6, pady=4)
        ttk.Label(readout, textvariable=self.temp_var, font=("Helvetica", 12, "bold")).grid(row=0, column=1, sticky=tk.W, padx=6)
        ttk.Label(readout, text="Tank Level:").grid(row=1, column=0, sticky=tk.W, padx=6, pady=4)
        ttk.Label(readout, textvariable=self.level_var, font=("Helvetica", 12, "bold")).grid(row=1, column=1, sticky=tk.W, padx=6)
        ttk.Label(readout, text="Actual Pump:").grid(row=2, column=0, sticky=tk.W, padx=6, pady=4)
        ttk.Label(readout, textvariable=self.pump_var, font=("Helvetica", 12, "bold")).grid(row=2, column=1, sticky=tk.W, padx=6)

        ctrl = ttk.LabelFrame(self.root, text="Operator Controls & Fault Injection", padding=12)
        ctrl.pack(fill=tk.X, padx=12, pady=6)
        ttk.Checkbutton(ctrl, text="Pump Request ON", variable=self.pump_req).grid(row=0, column=0, sticky=tk.W, padx=6, pady=3)
        ttk.Checkbutton(ctrl, text="Inject Heater Runaway", variable=self.heater_flt).grid(row=0, column=1, sticky=tk.W, padx=6, pady=3)
        ttk.Checkbutton(ctrl, text="Inject Rapid Drain", variable=self.drain_flt).grid(row=1, column=0, sticky=tk.W, padx=6, pady=3)
        ttk.Checkbutton(ctrl, text="Inject Sensor Fault", variable=self.sensor_flt).grid(row=1, column=1, sticky=tk.W, padx=6, pady=3)

        self.log_box = tk.Text(self.root, height=7, font=("Courier", 9), state=tk.DISABLED)
        self.log_box.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)

    def _tick(self) -> None:
        self.sim.set_pump_request(self.pump_req.get())
        self.sim.heater_override = self.heater_flt.get()
        self.sim.drain_override = self.drain_flt.get()
        self.sim.sensor_fault = self.sensor_flt.get()
        prev_len = len(self.sim.events)
        state = self.sim.step()

        self.temp_var.set(f"{state['temp_c']:.1f} °C")
        self.level_var.set(f"{state['level_pct']:.1f} %")
        self.pump_var.set("ON" if state["pump_actual"] else "OFF (INTERLOCKED)" if state["pump_cmd"] else "OFF")

        if state["interlock_ok"]:
            self.alarm_var.set("SYSTEM HEALTHY — INTERLOCK OK")
            self.banner.config(bg="#16a085")
        else:
            self.alarm_var.set(f"ALARM ACTIVE (code={state['alarm_code']}) — PUMP TRIPPED")
            self.banner.config(bg="#c0392b")

        if len(self.sim.events) > prev_len:
            ev = self.sim.events[-1]
            self.log_box.config(state=tk.NORMAL)
            self.log_box.insert(tk.END, f"[t={ev.step:04d}s] {ev.event} | T={ev.temp_c}C L={ev.level_pct}%\n")
            self.log_box.see(tk.END)
            self.log_box.config(state=tk.DISABLED)

        self.root.after(1000, self._tick)


if __name__ == "__main__":
    app_root = tk.Tk()
    TelemetryHMIDashboard(app_root)
    app_root.mainloop()
