"""
Conector Universal con iRacing SDK (memoria compartida en Windows) + Simulador Interactivo.
v1.1.0:
- Búsqueda recursiva universal de esquinas de neumáticos (`TiresAero -> LeftFrontTire`, `Tires -> LF`, `LeftFront`, etc.)
- Soporte multi-unidad nativo (`kPa`, `psi`, `bar`, `L`, `gal`, `mm`, `in`)
- Fusión con telemetría en vivo a 60 Hz (`LFcoldPressure`, `dcBrakeBias`, `dcTractionControl`, `dcABS`, `FuelLevel`)
  para que incluso mover perillas del volante (Blackbox) actualice el estado en verde al instante.
- Captura automática de `baseline_car_setup` al cargar un setup para calcular deltas relativos reales por carro.
"""

from __future__ import annotations
import copy
import ctypes
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import yaml

try:
    import irsdk  # type: ignore
except ImportError:  # pragma: no cover
    irsdk = None

from knowledge_base import CAR_PROFILES, TRACK_PROFILES, resolve_car_profile, resolve_track_profile


# Coincide exactamente con irsdk.TrackWetness (0..7)
WETNESS_LABELS_ES = {
    0: "Seco (Dry)",
    1: "Seco (Dry)",
    2: "Mayormente seco",
    3: "Chispeando / Muy ligero",
    4: "Pista húmeda (Damp / Wet)",
    5: "Mojado moderado (Wet)",
    6: "Muy mojado (Heavy Wet)",
    7: "Lluvia extrema / Charcos (Monsoon)",
}

CORNER_ALIASES: Dict[str, Tuple[str, ...]] = {
    "LeftFront": ("leftfronttire", "leftfront", "lf", "frontleft"),
    "RightFront": ("rightfronttire", "rightfront", "rf", "frontright"),
    "LeftRear": ("leftreartire", "leftrear", "lr", "rearleft"),
    "RightRear": ("rightreartire", "rightrear", "rr", "rearright"),
}


def parse_float_from_unit(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val)
    text = str(val).strip()
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        return default
    return float(match.group(0))


def pressure_to_kpa(raw_val: Any) -> float:
    if raw_val is None or raw_val == "":
        return 0.0
    text = str(raw_val).lower()
    num = parse_float_from_unit(text, 0.0)
    if num <= 0:
        return 0.0
    if "psi" in text or (num < 65.0 and "bar" not in text and "kpa" not in text):
        return round(num * 6.89476, 2)
    if "bar" in text or num < 5.5:
        return round(num * 100.0, 2)
    return round(num, 2)


def volume_to_liters(raw_val: Any) -> float:
    if raw_val is None or raw_val == "":
        return 0.0
    text = str(raw_val).lower()
    num = parse_float_from_unit(text, 0.0)
    if "gal" in text:
        return round(num * 3.78541, 2)
    return round(num, 2)


def parse_length_km(raw_length: Any) -> float:
    text = str(raw_length or "").lower()
    num = parse_float_from_unit(text, 4.5)
    if "mi" in text:
        return round(num * 1.60934, 3)
    return round(num, 3)


def find_corner_dict_in_setup(
    car_setup: Dict[str, Any],
    corner_key: str,
) -> Tuple[List[str], Dict[str, Any]]:
    """
    Encuentra el sub-diccionario de una esquina (`LeftFront`, etc.) sin importar si el carro usa
    `Tires -> LeftFront`, `TiresAero -> LeftFrontTire`, `Tires -> LF`, etc.
    """
    aliases = CORNER_ALIASES.get(corner_key, (corner_key.lower(),))
    best_match: Tuple[List[str], Dict[str, Any]] = ([], {})

    def _walk(node: Any, path: List[str]) -> None:
        nonlocal best_match
        if not isinstance(node, dict):
            return
        for k, v in node.items():
            next_path = path + [str(k)]
            if isinstance(v, dict):
                k_clean = re.sub(r"[^a-z0-9]", "", str(k).lower())
                if k_clean in aliases:
                    # Priorizar el que contiene StartingPressure o ColdPressure
                    v_keys_low = {str(vk).lower() for vk in v.keys()}
                    if any(pk in v_keys_low for pk in ("startingpressure", "coldpressure", "lasttempsomi", "lasthotpressure")):
                        best_match = (next_path, v)
                        return
                    if not best_match[1]:
                        best_match = (next_path, v)
                _walk(v, next_path)

    _walk(car_setup, [])
    return best_match


def list_local_sto_files(car_path: str) -> List[str]:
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


def build_mock_garage_setup(car_id: str, use_imperial: bool = False) -> Dict[str, Any]:
    car = resolve_car_profile(car_id)
    # Alinear presión mock inicial al escalón real de 0.5 psi (3.44738 kPa) de iRacing
    psi_half = round((car.optimal_cold_26c_kpa / 6.89476) * 2.0) / 2.0
    base_kpa = psi_half * 6.89476
    if use_imperial:
        p_str = f"{psi_half:.1f} psi"
        hot_hi = f"{round(((car.target_hot_kpa_min + car.target_hot_kpa_max) / 2 + 4) / 6.89476, 1):.1f} psi"
        fuel_str = f"{round(min(45.0, car.tank_capacity_liters * 0.45) / 3.78541, 1):.1f} gal"
        rh_f = "2.05 in"
        rh_r = "2.68 in"
    else:
        p_str = f"{int(round(base_kpa))} kPa"
        hot_hi = f"{int(round((car.target_hot_kpa_min + car.target_hot_kpa_max) / 2 + 4))} kPa"
        fuel_str = f"{min(45.0, round(car.tank_capacity_liters * 0.45, 1))} L"
        rh_f = "52.0 mm"
        rh_r = "68.0 mm"

    setup: Dict[str, Any] = {
        "UpdateCount": 1,
        "TiresAero": {
            "TireType": {"TireCompound": "Dry"},
            "LeftFrontTire": {
                "StartingPressure": p_str,
                "LastHotPressure": hot_hi,
                "LastTempsOMI": "91C, 87C, 82C",
            },
            "RightFrontTire": {
                "StartingPressure": p_str,
                "LastHotPressure": hot_hi,
                "LastTempsOMI": "80C, 85C, 89C",
            },
            "LeftRearTire": {
                "StartingPressure": p_str,
                "LastHotPressure": hot_hi,
                "LastTempsOMI": "93C, 89C, 85C",
            },
            "RightRearTire": {
                "StartingPressure": p_str,
                "LastHotPressure": hot_hi,
                "LastTempsOMI": "82C, 86C, 90C",
            },
        },
        "Chassis": {
            "Front": {
                "BrakePressureBias": f"{car.base_brake_bias:.1f}%",
                "ArbBlades": "3",
                "RideHeight": rh_f,
            },
            "Rear": {
                "FuelLevel": fuel_str,
                "ArbBlades": "3",
                "RideHeight": rh_r,
                "DiffPreload": "65 Nm",
            },
        },
    }

    if car.has_aero:
        setup["TiresAero"]["AeroSettings"] = {"RearWingSetting": "4 deg"}
    if car.has_abs or car.has_tc:
        in_car: Dict[str, Any] = {}
        if car.has_abs:
            in_car["AbsSetting"] = "4"
        if car.has_tc:
            in_car["TcSetting"] = "4"
        setup["BrakesDriveUnit"] = {"InCarDials": in_car}

    return setup


class IRacingConnector:
    def __init__(self) -> None:
        self._ir = irsdk.IRSDK() if irsdk is not None else None
        self.force_mock: bool = False

        # Guarda el CarSetup inicial de la sesión para calcular ajustes relativos válidos en cualquier carro
        self._baseline_signature: str = ""
        self.baseline_car_setup: Dict[str, Any] = {}

        default_mock = build_mock_garage_setup("ferrari296gt3")
        self.mock_state: Dict[str, Any] = {
            "car_path": "ferrari296gt3",
            "track_id": "spa",
            "track_temp_c": 39.5,
            "air_temp_c": 27.0,
            "wind_speed_kmh": 18.0,
            "wind_dir_deg": 180,
            "humidity_pct": 58,
            "track_wetness": 1,
            "precipitation_pct": 0.0,
            "is_fixed_setup": False,
            "use_imperial_units": False,
            "loaded_setup_name": "baseline_26c.sto",
            "in_garage": True,
            "avg_fuel_per_lap_l": 0.0,
            "car_setup": default_mock,
            "baseline_setup": copy.deepcopy(default_mock),
        }

    def reset_live_baseline_to_current(self) -> None:
        self._baseline_signature = ""

    def load_ibt_into_simulator(self, ibt_report: Dict[str, Any]) -> Dict[str, Any]:
        """Carga los datos reales de un archivo .ibt (de tu amigo o tuyo) en el Simulador."""
        if ibt_report.get("car_path"):
            self.mock_state["car_path"] = ibt_report["car_path"]
        if ibt_report.get("track_name"):
            tprof = resolve_track_profile(ibt_report["track_name"], ibt_report.get("track_display", ""))
            self.mock_state["track_id"] = tprof.track_id
        if ibt_report.get("track_temp_c"):
            self.mock_state["track_temp_c"] = float(ibt_report["track_temp_c"])
        if ibt_report.get("track_wetness") is not None:
            self.mock_state["track_wetness"] = int(ibt_report["track_wetness"])
        if ibt_report.get("measured_fuel_per_lap_liters"):
            self.mock_state["avg_fuel_per_lap_l"] = float(ibt_report["measured_fuel_per_lap_liters"])
        if ibt_report.get("loaded_setup_name"):
            self.mock_state["loaded_setup_name"] = str(ibt_report["loaded_setup_name"])
        raw_cs = ibt_report.get("raw_car_setup")
        if isinstance(raw_cs, dict) and len(raw_cs) > 0:
            self.mock_state["car_setup"] = copy.deepcopy(raw_cs)
            self.mock_state["baseline_setup"] = copy.deepcopy(raw_cs)
        return self.get_session_snapshot()

    def update_mock_scenario(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        car_changed = "car_path" in patch and patch["car_path"] != self.mock_state["car_path"]
        units_changed = "use_imperial_units" in patch and bool(patch["use_imperial_units"]) != bool(self.mock_state.get("use_imperial_units"))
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
            "use_imperial_units",
            "loaded_setup_name",
            "in_garage",
            "avg_fuel_per_lap_l",
        ):
            if key in patch and patch[key] is not None:
                self.mock_state[key] = patch[key]

        if "force_mock" in patch and patch["force_mock"] is not None:
            self.force_mock = bool(patch["force_mock"])

        if car_changed or units_changed or patch.get("reset_garage"):
            fresh = build_mock_garage_setup(
                self.mock_state["car_path"],
                bool(self.mock_state.get("use_imperial_units", False)),
            )
            self.mock_state["car_setup"] = fresh
            self.mock_state["baseline_setup"] = copy.deepcopy(fresh)

        return self.get_session_snapshot()

    def apply_mock_garage_value(self, setup_path: List[str], new_value: str) -> None:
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
            # Verificación instantánea (<0.01 ms) del evento de memoria compartida de iRacing en Windows
            # Evita el bloqueo TCP de 2 segundos de pyirsdk sobre 127.0.0.1:32034 cuando iRacing no está en pista 3D
            if hasattr(ctypes, "windll"):
                evt = ctypes.windll.kernel32.OpenEventW(0x00100000, False, "Local\\IRSDKDataValidEvent")
                if not evt:
                    return False
                ctypes.windll.kernel32.CloseHandle(evt)
            return bool(self._ir.startup())
        except Exception:
            return False

    def _read_full_car_setup_fallback(self) -> Dict[str, Any]:
        """Respaldo directo sobre mmap en caso de que CarSetup al final del YAML no termine en doble salto de línea."""
        if self._ir is None or not getattr(self._ir, "_header", None) or not getattr(self._ir, "_shared_mem", None):
            return {}
        try:
            cs = self._ir["CarSetup"]
            if isinstance(cs, dict) and len(cs) > 1:
                return copy.deepcopy(cs)
        except Exception:
            pass
        try:
            start = self._ir._header.session_info_offset
            end = start + self._ir._header.session_info_len
            raw = self._ir._shared_mem[start:end].rstrip(b"\x00").decode("utf-8", errors="replace")
            idx = raw.find("\nCarSetup:\n")
            if idx == -1:
                return {}
            sub = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw[idx + 1 :])
            if sub.endswith("..."):
                sub = sub[:-3]
            loader = getattr(irsdk, "CustomYamlSafeLoader", yaml.SafeLoader)
            parsed = yaml.load(sub, Loader=loader)
            if isinstance(parsed, dict) and isinstance(parsed.get("CarSetup"), dict):
                return parsed["CarSetup"]
        except Exception:
            pass
        return {}

    def get_session_snapshot(self) -> Dict[str, Any]:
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
            car_setup = self._read_full_car_setup_fallback()

            driver_idx = driver_info.get("DriverCarIdx", 0)
            drivers = driver_info.get("Drivers") or []
            player_driver: Dict[str, Any] = {}
            for d in drivers:
                if d.get("CarIdx") == driver_idx:
                    player_driver = d
                    break

            car_path = str(player_driver.get("CarPath") or "dynamic_car")
            car_screen_name = str(player_driver.get("CarScreenName") or car_path)
            loaded_setup_name = os.path.basename(str(driver_info.get("DriverSetupName") or "setup_activo.sto"))

            weekend_opts = weekend.get("WeekendOptions") or {}
            is_fixed = bool(int(weekend_opts.get("IsFixedSetup", 0)))

            track_name = str(weekend.get("TrackName") or "track")
            track_display = str(weekend.get("TrackDisplayName") or track_name)
            track_config = str(weekend.get("TrackConfigName") or "")
            full_track_display = (
                f"{track_display} ({track_config})"
                if track_config and track_config.lower() not in track_display.lower()
                else track_display
            )
            track_len_km = parse_length_km(weekend.get("TrackLength", "4.5 km"))
            altitude_m = int(round(parse_float_from_unit(weekend.get("TrackAltitude", "150 m"), 150.0)))

            # Capturar baseline cuando cambia carro, pista o archivo .sto cargado
            sig = f"{car_path}::{track_name}::{loaded_setup_name}"
            if sig != self._baseline_signature and isinstance(car_setup, dict) and len(car_setup) > 1:
                self._baseline_signature = sig
                self.baseline_car_setup = copy.deepcopy(car_setup)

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
            precip_pct = (
                round(float(precip_raw) * 100.0, 1)
                if precip_raw is not None
                else parse_float_from_unit(weekend.get("TrackPrecipitation"), 0.0)
            )

            fuel_level = self._safe_var("FuelLevel")
            in_garage = bool(self._safe_var("IsInGarage") or not self._safe_var("IsOnTrack"))

            # Controles en vivo a 60 Hz (Blackbox / perillas del volante + presiones frías en SDK)
            live_controls = {
                "dc_brake_bias": self._safe_var("dcBrakeBias"),
                "dc_tc": self._safe_var("dcTractionControl"),
                "dc_abs": self._safe_var("dcABS"),
                "lf_cold_kpa": self._safe_var("LFcoldPressure"),
                "rf_cold_kpa": self._safe_var("RFcoldPressure"),
                "lr_cold_kpa": self._safe_var("LRcoldPressure"),
                "rr_cold_kpa": self._safe_var("RRcoldPressure"),
                "fuel_level_l": fuel_level,
            }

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
                "telemetry": self._extract_tire_and_fuel_telemetry(car_setup, fuel_level, 0.0, live_controls),
                "live_controls": live_controls,
                "raw_car_setup": car_setup if isinstance(car_setup, dict) else {},
                "baseline_car_setup": self.baseline_car_setup or car_setup,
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
        wetness = int(st.get("track_wetness", 1))
        car_setup = copy.deepcopy(st["car_setup"])

        fuel_raw = (car_setup.get("Chassis") or {}).get("Rear", {}).get("FuelLevel", "35.0 L")
        fuel_liters = volume_to_liters(fuel_raw)

        return {
            "source": "simulator",
            "connected": False,
            "in_garage": bool(st.get("in_garage", True)),
            "is_fixed_setup": bool(st.get("is_fixed_setup", False)),
            "use_imperial_units": bool(st.get("use_imperial_units", False)),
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
                car_setup,
                fuel_liters,
                float(st.get("avg_fuel_per_lap_l", 0.0)),
                {},
            ),
            "live_controls": {},
            "raw_car_setup": car_setup,
            "baseline_car_setup": st.get("baseline_setup") or car_setup,
        }

    def _extract_tire_and_fuel_telemetry(
        self,
        car_setup: Dict[str, Any],
        fuel_level_liters: Optional[float],
        measured_fuel_per_lap: float,
        live_controls: Dict[str, Any],
    ) -> Dict[str, Any]:
        corners = {}
        live_cold_map = {
            "LeftFront": live_controls.get("lf_cold_kpa"),
            "RightFront": live_controls.get("rf_cold_kpa"),
            "LeftRear": live_controls.get("lr_cold_kpa"),
            "RightRear": live_controls.get("rr_cold_kpa"),
        }

        for key in ("LeftFront", "RightFront", "LeftRear", "RightRear"):
            cpath, cnode = find_corner_dict_in_setup(car_setup or {}, key)
            start_raw = cnode.get("StartingPressure") or cnode.get("ColdPressure") or ""
            hot_raw = cnode.get("LastHotPressure") or cnode.get("HotPressure") or ""
            is_imo = "LastTempsIMO" in cnode or "TempsIMO" in cnode
            temps_val = (
                cnode.get("LastTempsOMI")
                or cnode.get("TempsOMI")
                or cnode.get("LastTempsIMO")
                or cnode.get("TempsIMO")
                or ""
            )
            if isinstance(temps_val, list):
                temps_nums = [parse_float_from_unit(x) for x in temps_val]
            else:
                temps_nums = [parse_float_from_unit(x) for x in str(temps_val).split(",") if str(x).strip()]
            if is_imo and len(temps_nums) >= 3:
                temps_nums = list(reversed(temps_nums[:3]))

            cold_kpa = pressure_to_kpa(start_raw)
            live_kpa = live_cold_map.get(key)
            if cold_kpa <= 0 and isinstance(live_kpa, (int, float)) and live_kpa > 50:
                cold_kpa = round(float(live_kpa), 1)

            corners[key] = {
                "cold_kpa": cold_kpa,
                "last_hot_kpa": pressure_to_kpa(hot_raw),
                "temps_omi_c": temps_nums[:3] if len(temps_nums) >= 3 else [],
                "raw_starting": str(start_raw),
                "setup_path": cpath + ["StartingPressure"] if cpath else ["TiresAero", f"{key}Tire", "StartingPressure"],
            }

        return {
            "fuel_level_liters": round(float(fuel_level_liters or 0.0), 1),
            "measured_fuel_per_lap_liters": round(measured_fuel_per_lap, 2),
            "tires": corners,
        }
