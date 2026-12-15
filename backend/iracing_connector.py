"""
Conector con iRacing SDK (memoria compartida en Windows) + Simulador de Sesiones (Mock Mode).
Cuando iRacing está abierto en una sesión, lee automáticamente:
- Carro actual, nombre del setup (.sto) cargado y si la serie es Fixed u Open
- Pista, longitud, altitud y configuración
- Condiciones en tiempo real: TrackTemp, AirTemp, Viento, Humedad y Lluvia (TrackWetness)
- Estructura completa `CarSetup` YAML del garaje en vivo (y `UpdateCount`)
- Presiones en caliente y temperaturas O/M/I (Outer, Middle, Inner) al volver a boxes, más nivel de combustible.

Cuando iRacing está cerrado (o el usuario activa el Modo Simulador), ofrece una sesión simulada
100% interactiva con estructura `CarSetup` idéntica a la de iRacing.
"""

from __future__ import annotations
import copy
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import irsdk  # type: ignore
except ImportError:  # pragma: no cover
    irsdk = None

from knowledge_base import CAR_PROFILES, TRACK_PROFILES, resolve_car_profile, resolve_track_profile


WETNESS_LABELS_ES = {
    0: "Seco (Dry)",
    1: "Mayormente seco",
    2: "Humedad muy ligera",
    3: "Pista húmeda (Damp)",
    4: "Mojado moderado (Wet)",
    5: "Muy mojado (Heavy Wet)",
    6: "Lluvia extrema / Charcos (Monsoon)",
}


def parse_float_from_unit(val: Any, default: float = 0.0) -> float:
    """Extrae el primer número flotante de cadenas del SDK como '38.4 C', '7.00 km', '152 kPa', '-1.8 deg'."""
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val)
    text = str(val).strip()
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        return default
    return float(match.group(0))


def parse_length_km(raw_length: Any) -> float:
    text = str(raw_length or "").lower()
    num = parse_float_from_unit(text, 4.5)
    if "mi" in text:
        return round(num * 1.60934, 3)
    return round(num, 3)


def list_local_sto_files(car_path: str) -> List[str]:
    """Lista de forma segura (solo lectura) los archivos .sto guardados por el usuario en Documents/iRacing/setups."""
    if not car_path:
        return []
    docs = Path(os.path.expanduser("~")) / "Documents" / "iRacing" / "setups" / car_path
    if not docs.exists() or not docs.is_dir():
        return []
    found: List[str] = []
    try:
        for p in docs.rglob("*.sto"):
            rel = str(p.relative_to(docs)).replace("\\", "/")
            found.append(rel)
    except OSError:
        return []
    return sorted(found)[:30]


def build_mock_garage_setup(car_id: str) -> Dict[str, Any]:
    """
    Construye un árbol `CarSetup` YAML realista idéntico al que entrega el SDK de iRacing,
    con valores de un setup 'baseline' estándar a 26°C para comparar en vivo.
    """
    car = resolve_car_profile(car_id)
    base_p = int(round(car.optimal_cold_26c_kpa))

    setup: Dict[str, Any] = {
        "UpdateCount": 1,
        "TiresAero": {
            "TireType": {
                "TireCompound": "Dry"
            }
        },
        "Tires": {
            "LeftFront": {
                "StartingPressure": f"{base_p} kPa",
                "LastHotPressure": f"{int(round((car.target_hot_kpa_min + car.target_hot_kpa_max) / 2 + 4))} kPa",
                "LastTempsOMI": "91C, 87C, 82C",
                "TreadRemaining": "98%, 98%, 97%",
            },
            "RightFront": {
                "StartingPressure": f"{base_p} kPa",
                "LastHotPressure": f"{int(round((car.target_hot_kpa_min + car.target_hot_kpa_max) / 2 + 2))} kPa",
                "LastTempsOMI": "80C, 85C, 89C",
                "TreadRemaining": "99%, 98%, 98%",
            },
            "LeftRear": {
                "StartingPressure": f"{base_p} kPa",
                "LastHotPressure": f"{int(round((car.target_hot_kpa_min + car.target_hot_kpa_max) / 2 + 5))} kPa",
                "LastTempsOMI": "93C, 89C, 85C",
                "TreadRemaining": "97%, 97%, 96%",
            },
            "RightRear": {
                "StartingPressure": f"{base_p} kPa",
                "LastHotPressure": f"{int(round((car.target_hot_kpa_min + car.target_hot_kpa_max) / 2 + 2))} kPa",
                "LastTempsOMI": "82C, 86C, 90C",
                "TreadRemaining": "98%, 98%, 97%",
            },
        },
        "Chassis": {
            "Front": {
                "BrakePressureBias": f"{car.base_brake_bias:.1f}%",
                "ArbBlades": "3",
                "ToeIn": "-0.8 mm",
                "RideHeight": "52.0 mm",
            },
            "LeftFront": {
                "Camber": "-3.2 deg",
                "SpringPerchOffset": "0.0 mm",
            },
            "RightFront": {
                "Camber": "-3.2 deg",
                "SpringPerchOffset": "0.0 mm",
            },
            "LeftRear": {
                "Camber": "-2.3 deg",
                "SpringPerchOffset": "0.0 mm",
            },
            "RightRear": {
                "Camber": "-2.3 deg",
                "SpringPerchOffset": "0.0 mm",
            },
            "Rear": {
                "FuelLevel": f"{min(45.0, round(car.tank_capacity_liters * 0.45, 1))} L",
                "ArbBlades": "3",
                "RideHeight": "68.0 mm",
                "DiffPreload": "65 Nm",
            },
        },
    }

    if car.has_aero:
        setup["Chassis"]["Rear"]["WingSetting"] = "4 deg"
    if car.has_abs or car.has_tc:
        in_car: Dict[str, Any] = {}
        if car.has_abs:
            in_car["AbsSetting"] = "4"
        if car.has_tc:
            in_car["TcSetting"] = "4"
            in_car["Tc2Setting"] = "4"
        setup["BrakesDriveUnit"] = {"InCarDials": in_car}

    return setup


class IRacingConnector:
    """Gestiona la lectura en tiempo real de iRacing SDK o del Simulador Interactivo."""

    def __init__(self) -> None:
        self._ir = irsdk.IRSDK() if irsdk is not None else None
        self.force_mock: bool = False

        # Estado del Simulador (Mock) listo para probar escenarios extremos desde el primer segundo
        self.mock_state: Dict[str, Any] = {
            "car_path": "ferrari296gt3",
            "track_id": "spa",
            "track_temp_c": 39.5,  # Pista caliente típica donde los setups copiados fallan
            "air_temp_c": 27.0,
            "wind_speed_kmh": 18.0,
            "wind_dir_deg": 180,
            "humidity_pct": 58,
            "track_wetness": 0,  # 0..6 (sistema Tempest de iRacing)
            "precipitation_pct": 0.0,
            "is_fixed_setup": False,
            "loaded_setup_name": "baseline_alien_22c.sto",
            "in_garage": True,
            "avg_fuel_per_lap_l": 0.0,  # 0 = estimar por física del carro y pista
            "car_setup": build_mock_garage_setup("ferrari296gt3"),
        }

    def update_mock_scenario(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        car_changed = "car_path" in patch and patch["car_path"] != self.mock_state["car_path"]
        for key in (
            "car_path",
            "track_id",
            "track_temp_c",
            "air_temp_c",
            "wind_speed_kmh",
            "wind_dir_deg",
            "humidity_pct",
            "track_wetness",
            "precipitation_pct",
            "is_fixed_setup",
            "loaded_setup_name",
            "in_garage",
            "avg_fuel_per_lap_l",
        ):
            if key in patch and patch[key] is not None:
                self.mock_state[key] = patch[key]

        if "force_mock" in patch and patch["force_mock"] is not None:
            self.force_mock = bool(patch["force_mock"])

        if car_changed or patch.get("reset_garage"):
            self.mock_state["car_setup"] = build_mock_garage_setup(self.mock_state["car_path"])

        return self.get_session_snapshot()

    def apply_mock_garage_value(self, setup_path: List[str], new_value: str) -> None:
        """
        Permite simular que el usuario movió un parámetro y pulsó 'Apply' en el garaje de iRacing,
        incrementando `UpdateCount` igual que hace el simulador real.
        """
        setup = self.mock_state["car_setup"]
        node = setup
        for key in setup_path[:-1]:
            if key not in node or not isinstance(node[key], dict):
                node[key] = {}
            node = node[key]
        if setup_path:
            node[setup_path[-1]] = new_value
            setup["UpdateCount"] = int(setup.get("UpdateCount", 1)) + 1

    def _try_connect_live(self) -> bool:
        if self._ir is None or self.force_mock:
            return False
        try:
            if self._ir.is_initialized and self._ir.is_connected:
                return True
            if self._ir.is_initialized and not self._ir.is_connected:
                self._ir.shutdown()
            return bool(self._ir.startup())
        except Exception:
            return False

    def get_session_snapshot(self) -> Dict[str, Any]:
        """Devuelve una instantánea unificada tanto si proviene de iRacing en vivo como del Simulador."""
        if self._try_connect_live():
            live = self._read_live_iracing()
            if live is not None:
                return live
        return self._read_mock_session()

    def _read_live_iracing(self) -> Optional[Dict[str, Any]]:
        assert self._ir is not None
        try:
            self._ir.freeze_var_buffer_latest()
            weekend = self._ir["WeekendInfo"] or {}
            driver_info = self._ir["DriverInfo"] or {}
            car_setup = copy.deepcopy(self._ir["CarSetup"] or {})

            driver_idx = driver_info.get("DriverCarIdx", 0)
            drivers = driver_info.get("Drivers") or []
            player_driver: Dict[str, Any] = {}
            for d in drivers:
                if d.get("CarIdx") == driver_idx:
                    player_driver = d
                    break

            car_path = str(player_driver.get("CarPath") or "dynamic_car")
            car_screen_name = str(player_driver.get("CarScreenName") or car_path)
            loaded_setup_name = str(driver_info.get("DriverSetupName") or "setup_activo.sto")
            if "\\" in loaded_setup_name or "/" in loaded_setup_name:
                loaded_setup_name = os.path.basename(loaded_setup_name)

            weekend_opts = weekend.get("WeekendOptions") or {}
            is_fixed = bool(int(weekend_opts.get("IsFixedSetup", 0)))

            track_name = str(weekend.get("TrackName") or "track")
            track_display = str(weekend.get("TrackDisplayName") or track_name)
            track_config = str(weekend.get("TrackConfigName") or "")
            full_track_display = f"{track_display} ({track_config})" if track_config and track_config.lower() not in track_display.lower() else track_display
            track_len_km = parse_length_km(weekend.get("TrackLength", "4.5 km"))
            altitude_m = int(round(parse_float_from_unit(weekend.get("TrackAltitude", "150 m"), 150.0)))

            # Variables de telemetría a 60 Hz con fallback a WeekendInfo
            track_temp = self._safe_var("TrackTempCrew") or self._safe_var("TrackTemp")
            if track_temp is None or track_temp <= 0:
                track_temp = parse_float_from_unit(weekend.get("TrackSurfaceTemp"), 26.0)

            air_temp = self._safe_var("AirTemp")
            if air_temp is None or air_temp <= 0:
                air_temp = parse_float_from_unit(weekend.get("TrackAirTemp"), 22.0)

            wind_vel_ms = self._safe_var("WindVel")
            if wind_vel_ms is None:
                wind_vel_ms = parse_float_from_unit(weekend.get("TrackWindVel"), 2.0)
            wind_kmh = round(float(wind_vel_ms) * 3.6, 1)

            wind_dir_rad = self._safe_var("WindDir")
            if wind_dir_rad is None:
                wind_dir_rad = parse_float_from_unit(weekend.get("TrackWindDir"), 0.0)
            wind_deg = int(round((math.degrees(float(wind_dir_rad))) % 360))

            rel_hum = self._safe_var("RelativeHumidity")
            if rel_hum is not None and rel_hum <= 1.0:
                humidity_pct = int(round(rel_hum * 100))
            elif rel_hum is not None:
                humidity_pct = int(round(rel_hum))
            else:
                humidity_pct = int(round(parse_float_from_unit(weekend.get("TrackRelativeHumidity"), 50)))

            wetness_raw = self._safe_var("TrackWetness")
            wetness = int(wetness_raw) if wetness_raw is not None else 0
            precip_raw = self._safe_var("Precipitation")
            precip_pct = round(float(precip_raw) * 100.0, 1) if precip_raw is not None else parse_float_from_unit(weekend.get("TrackPrecipitation"), 0.0)

            fuel_level = self._safe_var("FuelLevel")
            in_garage = bool(self._safe_var("IsInGarage") or not self._safe_var("IsOnTrack"))

            car_prof = resolve_car_profile(car_path, car_screen_name, car_setup)
            track_prof = resolve_track_profile(track_name, full_track_display, track_len_km, altitude_m)

            return {
                "source": "iracing_live",
                "connected": True,
                "in_garage": in_garage,
                "is_fixed_setup": is_fixed,
                "loaded_setup_name": loaded_setup_name,
                "setup_update_count": int(car_setup.get("UpdateCount", 0)) if isinstance(car_setup, dict) else 0,
                "car": {
                    "car_id": car_prof.car_id,
                    "raw_car_path": car_path,
                    "name": car_screen_name or car_prof.name,
                    "category": car_prof.category,
                    "layout": car_prof.layout,
                    "has_aero": car_prof.has_aero,
                    "has_abs": car_prof.has_abs,
                    "has_tc": car_prof.has_tc,
                    "has_wet_tire_compound": car_prof.has_wet_tire_compound,
                    "quirks_es": car_prof.quirks_es,
                    "local_sto_files": list_local_sto_files(car_path),
                },
                "track": {
                    "track_id": track_prof.track_id,
                    "name": full_track_display or track_prof.name,
                    "length_km": track_len_km,
                    "altitude_m": altitude_m,
                    "downforce_level": track_prof.downforce_level,
                    "kerb_severity": track_prof.kerb_severity,
                    "bumpiness": track_prof.bumpiness,
                    "braking_severity": track_prof.braking_severity,
                    "loaded_side": track_prof.loaded_side,
                    "notes_es": track_prof.notes_es,
                },
                "conditions": {
                    "track_temp_c": round(float(track_temp), 1),
                    "air_temp_c": round(float(air_temp), 1),
                    "wind_speed_kmh": wind_kmh,
                    "wind_dir_deg": wind_deg,
                    "humidity_pct": humidity_pct,
                    "track_wetness": wetness,
                    "track_wetness_label": WETNESS_LABELS_ES.get(wetness, "Seco"),
                    "precipitation_pct": precip_pct,
                },
                "telemetry": self._extract_tire_and_fuel_telemetry(car_setup, fuel_level, 0.0),
                "raw_car_setup": car_setup if isinstance(car_setup, dict) else {},
            }
        except Exception:
            return None

    def _safe_var(self, name: str) -> Optional[Any]:
        if self._ir is None:
            return None
        try:
            return self._ir[name]
        except Exception:
            return None

    def _read_mock_session(self) -> Dict[str, Any]:
        st = self.mock_state
        car_prof = resolve_car_profile(st["car_path"], "", st["car_setup"])
        track_prof = TRACK_PROFILES.get(st["track_id"]) or resolve_track_profile(st["track_id"])
        wetness = int(st.get("track_wetness", 0))
        car_setup = copy.deepcopy(st["car_setup"])

        fuel_str = (
            car_setup.get("Chassis", {}).get("Rear", {}).get("FuelLevel", "35.0 L")
        )
        fuel_level = parse_float_from_unit(fuel_str, 35.0)

        return {
            "source": "simulator",
            "connected": False,
            "in_garage": bool(st.get("in_garage", True)),
            "is_fixed_setup": bool(st.get("is_fixed_setup", False)),
            "loaded_setup_name": str(st.get("loaded_setup_name", "baseline.sto")),
            "setup_update_count": int(car_setup.get("UpdateCount", 1)),
            "car": {
                "car_id": car_prof.car_id,
                "raw_car_path": st["car_path"],
                "name": car_prof.name,
                "category": car_prof.category,
                "layout": car_prof.layout,
                "has_aero": car_prof.has_aero,
                "has_abs": car_prof.has_abs,
                "has_tc": car_prof.has_tc,
                "has_wet_tire_compound": car_prof.has_wet_tire_compound,
                "quirks_es": car_prof.quirks_es,
                "local_sto_files": list_local_sto_files(st["car_path"]),
            },
            "track": {
                "track_id": track_prof.track_id,
                "name": track_prof.name,
                "length_km": track_prof.length_km,
                "altitude_m": track_prof.altitude_m,
                "downforce_level": track_prof.downforce_level,
                "kerb_severity": track_prof.kerb_severity,
                "bumpiness": track_prof.bumpiness,
                "braking_severity": track_prof.braking_severity,
                "loaded_side": track_prof.loaded_side,
                "notes_es": track_prof.notes_es,
            },
            "conditions": {
                "track_temp_c": round(float(st["track_temp_c"]), 1),
                "air_temp_c": round(float(st["air_temp_c"]), 1),
                "wind_speed_kmh": round(float(st["wind_speed_kmh"]), 1),
                "wind_dir_deg": int(st["wind_dir_deg"]),
                "humidity_pct": int(st["humidity_pct"]),
                "track_wetness": wetness,
                "track_wetness_label": WETNESS_LABELS_ES.get(wetness, "Seco"),
                "precipitation_pct": round(float(st.get("precipitation_pct", 0.0)), 1),
            },
            "telemetry": self._extract_tire_and_fuel_telemetry(
                car_setup, fuel_level, float(st.get("avg_fuel_per_lap_l", 0.0))
            ),
            "raw_car_setup": car_setup,
        }

    def _extract_tire_and_fuel_telemetry(
        self,
        car_setup: Dict[str, Any],
        fuel_level: Optional[float],
        measured_fuel_per_lap: float,
    ) -> Dict[str, Any]:
        tires_node = (car_setup or {}).get("Tires", {}) if isinstance(car_setup, dict) else {}
        corners = {}
        for key in ("LeftFront", "RightFront", "LeftRear", "RightRear"):
            cnode = tires_node.get(key, {}) if isinstance(tires_node, dict) else {}
            start_raw = cnode.get("StartingPressure") or cnode.get("ColdPressure") or ""
            hot_raw = cnode.get("LastHotPressure") or cnode.get("HotPressure") or ""
            temps_raw = str(cnode.get("LastTempsOMI") or cnode.get("TempsOMI") or "")
            temps_nums = [parse_float_from_unit(x) for x in temps_raw.split(",") if x.strip()]
            corners[key] = {
                "cold_kpa": self._pressure_to_kpa(start_raw),
                "last_hot_kpa": self._pressure_to_kpa(hot_raw),
                "temps_omi_c": temps_nums[:3] if len(temps_nums) >= 3 else [],
                "raw_starting": str(start_raw),
            }
        return {
            "fuel_level_liters": round(float(fuel_level or 0.0), 1),
            "measured_fuel_per_lap_liters": round(measured_fuel_per_lap, 2),
            "tires": corners,
        }

    @staticmethod
    def _pressure_to_kpa(raw_val: Any) -> float:
        if not raw_val:
            return 0.0
        text = str(raw_val).lower()
        num = parse_float_from_unit(text, 0.0)
        if num <= 0:
            return 0.0
        # Si el garaje del usuario está en PSI (típico 18..36 psi), convertimos a kPa
        if "psi" in text or (num < 60.0 and "bar" not in text and "kpa" not in text):
            return round(num * 6.89476, 1)
        if "bar" in text or num < 5.0:
            return round(num * 100.0, 1)
        return round(num, 1)
