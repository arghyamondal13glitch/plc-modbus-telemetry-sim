"""Hardware-free PLC/MODBUS holding-register simulator & alarm state machine.

Models a simplified thermal fluid-tank unit with:
- 16-bit scaled holding registers (engineering units <-> raw integer words)
- Automatic safety interlocks (over-temperature trip & low-level dry-run lockout)
- Explicit sensor/process fault injection for V&V testing
- Structured alarm/event logging
"""

from __future__ import annotations

from dataclasses import dataclass, field


# Generic demonstration register map (completely synthetic / non-proprietary)
REG_TEMP_X10 = 0        # deg C * 10  (e.g., 250 -> 25.0 C)
REG_LEVEL_X10 = 1       # % * 10      (e.g., 600 -> 60.0 %)
REG_PUMP_CMD = 2        # 0 = OFF, 1 = ON (operator request)
REG_PUMP_ACTUAL = 3     # 0 = OFF, 1 = ON (after interlock gating)
REG_ALARM_CODE = 4      # bitmask: 1=HIGH_TEMP, 2=LOW_LEVEL, 4=SENSOR_FAULT
REG_INTERLOCK_OK = 5    # 1 = healthy, 0 = tripped

ALARM_NONE = 0
ALARM_HIGH_TEMP = 1
ALARM_LOW_LEVEL = 2
ALARM_SENSOR_FAULT = 4


@dataclass
class PlantThresholds:
    high_temp_trip_c: float = 80.0
    high_temp_clear_c: float = 72.0
    low_level_trip_pct: float = 15.0
    low_level_clear_pct: float = 25.0
    valid_temp_min_c: float = -10.0
    valid_temp_max_c: float = 150.0


@dataclass
class TelemetryEvent:
    step: int
    event: str
    temp_c: float
    level_pct: float
    alarm_code: int
    pump_actual: int


@dataclass
class HoldingRegisterBank:
    """In-memory 16-bit unsigned holding-register bank mirroring MODBUS semantics."""

    size: int = 16
    registers: list[int] = field(init=False)

    def __post_init__(self) -> None:
        self.registers = [0] * self.size

    def write(self, address: int, value: int) -> None:
        if not (0 <= address < self.size):
            raise IndexError(f"Register address {address} out of bounds [0, {self.size - 1}].")
        if not (0 <= int(value) <= 65535):
            raise ValueError(f"Register value {value} must fit uint16 [0, 65535].")
        self.registers[address] = int(value)

    def read(self, address: int) -> int:
        if not (0 <= address < self.size):
            raise IndexError(f"Register address {address} out of bounds [0, {self.size - 1}].")
        return self.registers[address]

    def read_block(self, start: int, count: int) -> list[int]:
        if start < 0 or count < 0 or start + count > self.size:
            raise IndexError("Register block out of bounds.")
        return list(self.registers[start : start + count])


class ProcessTelemetrySimulator:
    """Simulates tank process dynamics, register updates, alarms, and interlocks."""

    def __init__(self, thresholds: PlantThresholds | None = None) -> None:
        self.thresholds = thresholds or PlantThresholds()
        self.bank = HoldingRegisterBank()
        self.step_count = 0
        self.temp_c = 28.0
        self.level_pct = 62.0
        self.pump_requested = True
        self.sensor_fault = False
        self.heater_override = False
        self.drain_override = False
        self._high_temp_latched = False
        self._low_level_latched = False
        self.events: list[TelemetryEvent] = []
        self._sync_registers(prev_alarm=ALARM_NONE)

    def set_pump_request(self, on: bool) -> None:
        self.pump_requested = bool(on)
        self.bank.write(REG_PUMP_CMD, 1 if self.pump_requested else 0)

    def step(self) -> dict[str, float | int | bool]:
        """Advance plant by 1 discrete second and evaluate interlocks."""
        self.step_count += 1
        prev_alarm = self.bank.read(REG_ALARM_CODE)

        # Thermal dynamics
        if self.heater_override:
            self.temp_c += 4.2
        elif self.pump_requested and not (self._high_temp_latched or self._low_level_latched):
            self.temp_c += 0.35
        else:
            self.temp_c += (25.0 - self.temp_c) * 0.10

        # Tank level dynamics
        if self.drain_override:
            self.level_pct -= 5.0
        elif self.pump_requested and not (self._high_temp_latched or self._low_level_latched):
            self.level_pct -= 0.4
        else:
            self.level_pct += 1.8

        self.level_pct = max(0.0, min(100.0, self.level_pct))
        reported_temp = 999.0 if self.sensor_fault else self.temp_c
        reported_temp = max(0.0, min(1000.0, reported_temp))

        # Hysteretic safety interlocks
        th = self.thresholds
        if reported_temp > th.valid_temp_max_c or reported_temp < th.valid_temp_min_c:
            sensor_bad = True
        else:
            sensor_bad = False

        if not sensor_bad:
            if reported_temp >= th.high_temp_trip_c:
                self._high_temp_latched = True
            elif reported_temp <= th.high_temp_clear_c:
                self._high_temp_latched = False

        if self.level_pct <= th.low_level_trip_pct:
            self._low_level_latched = True
        elif self.level_pct >= th.low_level_clear_pct:
            self._low_level_latched = False

        alarm_code = ALARM_NONE
        if self._high_temp_latched:
            alarm_code |= ALARM_HIGH_TEMP
        if self._low_level_latched:
            alarm_code |= ALARM_LOW_LEVEL
        if sensor_bad:
            alarm_code |= ALARM_SENSOR_FAULT

        interlock_ok = alarm_code == ALARM_NONE
        pump_actual = 1 if (self.pump_requested and interlock_ok) else 0

        self.bank.write(REG_TEMP_X10, int(round(reported_temp * 10.0)))
        self.bank.write(REG_LEVEL_X10, int(round(self.level_pct * 10.0)))
        self.bank.write(REG_PUMP_CMD, 1 if self.pump_requested else 0)
        self.bank.write(REG_PUMP_ACTUAL, pump_actual)
        self.bank.write(REG_ALARM_CODE, alarm_code)
        self.bank.write(REG_INTERLOCK_OK, 1 if interlock_ok else 0)

        self._sync_events(prev_alarm, alarm_code, reported_temp, pump_actual)

        return {
            "step": self.step_count,
            "temp_c": round(reported_temp, 2),
            "level_pct": round(self.level_pct, 2),
            "pump_cmd": 1 if self.pump_requested else 0,
            "pump_actual": pump_actual,
            "alarm_code": alarm_code,
            "interlock_ok": interlock_ok,
        }

    def _sync_registers(self, prev_alarm: int) -> None:
        self.bank.write(REG_TEMP_X10, int(round(self.temp_c * 10.0)))
        self.bank.write(REG_LEVEL_X10, int(round(self.level_pct * 10.0)))
        self.bank.write(REG_PUMP_CMD, 1 if self.pump_requested else 0)
        self.bank.write(REG_PUMP_ACTUAL, 1 if self.pump_requested else 0)
        self.bank.write(REG_ALARM_CODE, prev_alarm)
        self.bank.write(REG_INTERLOCK_OK, 1)

    def _sync_events(self, prev_alarm: int, alarm_code: int, temp_c: float, pump_actual: int) -> None:
        if alarm_code != prev_alarm:
            labels = []
            if alarm_code & ALARM_HIGH_TEMP:
                labels.append("HIGH_TEMP")
            if alarm_code & ALARM_LOW_LEVEL:
                labels.append("LOW_LEVEL")
            if alarm_code & ALARM_SENSOR_FAULT:
                labels.append("SENSOR_FAULT")
            msg = "CLEARED" if alarm_code == ALARM_NONE else "TRIP:" + "+".join(labels)
            self.events.append(
                TelemetryEvent(
                    step=self.step_count,
                    event=msg,
                    temp_c=round(temp_c, 2),
                    level_pct=round(self.level_pct, 2),
                    alarm_code=alarm_code,
                    pump_actual=pump_actual,
                )
            )
