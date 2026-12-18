"""
Conector Universal con iRacing SDK (memoria compartida en Windows) + Simulador Interactivo.
v1.5.0:
- Busqueda recursiva universal de esquinas de neumaticos (`TiresAero -> LeftFrontTire`, `Tires -> LF`, `LeftFront`, etc.)
- Deteccion nativa de circuitos tipo Ovalo / Superspeedway (`TrackType`), limites BoP de combustible (`DriverCarMaxFuelPct`),
  tiempo de vuelta estimado por SDK (`DriverCarEstLapTime`), formato oficial de carrera (`SessionInfo -> Sessions`)
  y estado real de Inspeccion Tecnica (`DriverSetupPassedTech` + alturas estaticas de marcha y alertas "Demasiado bajo").
- Soporte multi-unidad nativo (`kPa`, `psi`, `bar`, `L`, `gal`, `mm`, `in`)
- Fusion con telemetria en vivo a 60 Hz (`LFcoldPressure`, `dcBrakeBias`, `dcTractionControl`, `dcABS`, `FuelLevel`).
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
    4: "Pista humeda (Damp / Wet)",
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

TECH_TOO_LOW_MARKERS = ("demasiado bajo", "too low", "muy bajo")
TECH_TOO_HIGH_MARKERS = ("demasiado alto", "too high", "muy alto")
TECH_GENERIC_FAIL_MARKERS = ("tech failed", "fallida", "fallido", "invalid", "illegal", "fuera de rango")


def parse_float_from_unit(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val)
    text = str(val).strip().replace(",", ".")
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


def distance_to_mm(raw_val: Any) -> Optional[float]:
    if raw_val is None or raw_val == "":
        return None
    text = str(raw_val).strip().lower()
    if not re.search(r"\d", text):
        return None
    num = parse_float_from_unit(text, -9999.0)
    if num <= -9990.0:
        return None
    if "in" in text and "min" not in text:
        return round(num * 25.4, 2)
    if "cm" in text:
        return round(num * 10.0, 2)
    return round(num, 2)


def parse_length_km(raw_length: Any) -> float:
    text = str(raw_length or "").lower()
    num = parse_float_from_unit(text, 4.5)
    if "mi" in text:
        return round(num * 1.60934, 3)
    return round(num, 3)


def is_oval_track_type(track_type: str, track_name: str = "", track_display: str = "") -> bool:
    tt = (track_type or "").strip().lower()
    combined = f"{track_name} {track_display}".lower()
    if "road" in tt or "street" in tt:
        return False
    if "roval" in combined or "road course" in combined or "combined" in combined or "grand prix" in combined:
        return False
    if any(k in tt for k in ("oval", "speedway")):
        return True
    if not tt and any(
        k in combined
        for k in ("talladega", "charlotte_oval", "charlotte 2025 oval", "daytona_oval", "bristol", "martinsville", "pocono", "michigan", "darlington", "richmond", "iowa", "lasvegas", "homestead_oval", "texas_oval", "atlanta_oval")
    ):
        return True
    return False


def classify_oval_subtype(track_type: str, length_km: float) -> str:
    tt = (track_type or "").strip().lower()
    if "super" in tt or length_km >= 3.8:
        return "superspeedway"
    if "short" in tt or length_km < 1.65:
        return "short_oval"
    return "intermediate_oval"


def extract_official_race_format(session_info: Any) -> Dict[str, Any]:
    """
    Lee `SessionInfo -> Sessions` del YAML de iRacing para obtener vueltas y/o minutos oficiales de carrera.
    Ignora topes de 24 horas (86400 s) que iRacing coloca como tiempo ilimitado en carreras por vueltas.
    """
    result: Dict[str, Any] = {
        "official_race_laps": 0,
        "official_race_minutes": 0.0,
        "current_session_type": "Practice",
        "has_official_race": False,
    }
    if not isinstance(session_info, dict):
        return result
    sessions = session_info.get("Sessions")
    if not isinstance(sessions, list) or not sessions:
        return result

    last_sess = sessions[-1] if isinstance(sessions[-1], dict) else {}
    result["current_session_type"] = str(last_sess.get("SessionType") or last_sess.get("SessionName") or "Practice")

    race_candidates: List[Dict[str, Any]] = []
    for s in sessions:
        if not isinstance(s, dict):
            continue
        stype = str(s.get("SessionType") or "").lower()
        sname = str(s.get("SessionName") or "").lower()
        if "race" in stype or "race" in sname or "feature" in sname:
            race_candidates.append(s)

    if not race_candidates:
        return result

    chosen = race_candidates[-1]
    raw_laps = str(chosen.get("SessionLaps") or "unlimited").strip().lower()
    raw_time = str(chosen.get("SessionTime") or "unlimited").strip().lower()

    laps_val = 0
    if raw_laps != "unlimited" and re.search(r"\d", raw_laps):
        laps_val = max(0, int(round(parse_float_from_unit(raw_laps, 0.0))))

    mins_val = 0.0
    if raw_time != "unlimited" and re.search(r"\d", raw_time):
        secs = parse_float_from_unit(raw_time, 0.0)
        # iRacing usa 86400.0000 sec cuando la carrera es estrictamente por vueltas
        if 60.0 <= secs < 43200.0:
            mins_val = round(secs / 60.0, 1)

    result["official_race_laps"] = laps_val
    result["official_race_minutes"] = mins_val
    result["has_official_race"] = bool(laps_val > 0 or mins_val > 0.0)
    return result


def find_fuel_raw_in_setup(car_setup: Dict[str, Any]) -> Optional[str]:
    if not isinstance(car_setup, dict):
        return None
    found: Optional[str] = None

    def _walk(node: Any) -> None:
        nonlocal found
        if found is not None or not isinstance(node, dict):
            return
        for k, v in node.items():
            if isinstance(v, dict):
                _walk(v)
            elif str(k).lower() == "fuellevel" and v is not None:
                found = str(v)
                return

    _walk(car_setup)
    return found


def inspect_car_setup_tech_and_heights(
    car_setup: Dict[str, Any],
    driver_passed_tech: Optional[int] = None,
) -> Dict[str, Any]:
    explicit_fails: List[Dict[str, Any]] = []
    too_low_locations: List[str] = []
    too_high_locations: List[str] = []
    ride_heights_mm: Dict[str, float] = {}
    cambers_deg: Dict[str, float] = {}

    def _classify_location(path: List[str]) -> str:
        joined = " ".join(path).lower()
        if "leftfront" in joined or "lf" in path[-2].lower() if len(path) >= 2 else False:
            return "LeftFront"
        if "rightfront" in joined:
            return "RightFront"
        if "leftrear" in joined:
            return "LeftRear"
        if "rightrear" in joined:
            return "RightRear"
        if "front" in joined:
            return "Front"
        if "rear" in joined:
            return "Rear"
        return path[-2] if len(path) >= 2 else "Chassis"

    def _walk(node: Any, path: List[str]) -> None:
        if not isinstance(node, dict):
            return
        for k, v in node.items():
            next_path = path + [str(k)]
            kl = str(k).lower()
            if any(ex in kl for ex in ("aerobalancecalc", "aerocalculator", "calculator")):
                continue
            if isinstance(v, dict):
                _walk(v, next_path)
            else:
                val_str = str(v or "").strip()
                val_low = val_str.lower()
                loc = _classify_location(next_path)

                if any(m in val_low for m in TECH_TOO_LOW_MARKERS):
                    explicit_fails.append({"path": next_path, "location": loc, "issue": "too_low", "raw": val_str})
                    if loc not in too_low_locations:
                        too_low_locations.append(loc)
                elif any(m in val_low for m in TECH_TOO_HIGH_MARKERS):
                    explicit_fails.append({"path": next_path, "location": loc, "issue": "too_high", "raw": val_str})
                    if loc not in too_high_locations:
                        too_high_locations.append(loc)
                elif any(m in val_low for m in TECH_GENERIC_FAIL_MARKERS):
                    explicit_fails.append({"path": next_path, "location": loc, "issue": "invalid", "raw": val_str})

                if kl in ("rideheight", "frontrideheight", "rearrideheight") and "atSpeed".lower() not in kl:
                    mm = distance_to_mm(v)
                    if mm is not None and mm > 0:
                        if "frontrideheight" in kl:
                            ride_heights_mm["Front"] = mm
                        elif "rearrideheight" in kl:
                            ride_heights_mm["Rear"] = mm
                        else:
                            ride_heights_mm[loc] = mm

                if kl == "camber" and re.search(r"\d", val_str):
                    deg_val = parse_float_from_unit(val_str, 999.0)
                    if -15.0 <= deg_val <= 15.0:
                        cambers_deg[loc] = round(deg_val, 2)

    if isinstance(car_setup, dict):
        _walk(car_setup, [])

    sdk_ok = True if driver_passed_tech is None else bool(int(driver_passed_tech) != 0)
    if explicit_fails:
        sdk_ok = False

    return {
        "sdk_passed_tech": sdk_ok,
        "explicit_fails": explicit_fails,
        "too_low_locations": too_low_locations,
        "too_high_locations": too_high_locations,
        "ride_heights_mm": ride_heights_mm,
        "cambers_deg": cambers_deg,
    }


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
                    v_keys_low = {str(vk).lower() for vk in v.keys()}
                    if any(pk in v_keys_low for pk in ("startingpressure", "coldpressure", "lasttempsomi", "lasttempsimo", "lasthotpressure")):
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


def build_mock_garage_setup(
    car_id: str,
    use_imperial: bool = False,
    track_id: str = "spa",
) -> Dict[str, Any]:
    car = resolve_car_profile(car_id)
    track = TRACK_PROFILES.get(track_id) or resolve_track_profile(track_id)
    is_oval = bool(getattr(track, "is_oval", False))

    def _fmt_p(kpa_val: float) -> str:
        psi_h = round((kpa_val / 6.89476) * 2.0) / 2.0
        if use_imperial:
            return f"{psi_h:.1f} psi"
        return f"{int(round(psi_h * 6.89476))} kPa"

    if is_oval:
        is_ss = track.length_km >= 3.8
        left_kpa = getattr(car, "superspeedway_left_cold_kpa", 207.0) if is_ss else getattr(car, "oval_left_cold_kpa", 138.0)
        right_kpa = getattr(car, "superspeedway_right_cold_kpa", 345.0) if is_ss else getattr(car, "oval_right_cold_kpa", 276.0)
        lf_str = _fmt_p(left_kpa)
        lr_str = _fmt_p(left_kpa)
        rf_str = _fmt_p(right_kpa)
        rr_str = _fmt_p(right_kpa)
        hot_l = _fmt_p(left_kpa + 18.0)
        hot_r = _fmt_p(right_kpa + 32.0)
    else:
        lf_str = _fmt_p(car.optimal_cold_26c_kpa + car.front_bias_offset_kpa)
        rf_str = lf_str
        lr_str = _fmt_p(car.optimal_cold_26c_kpa)
        rr_str = lr_str
        hot_mid = (car.target_hot_kpa_min + car.target_hot_kpa_max) / 2.0 + 3.0
        hot_l = _fmt_p(hot_mid)
        hot_r = hot_l

    if use_imperial:
        fuel_str = f"{round(min(45.0, car.tank_capacity_liters * 0.45) / 3.78541, 1):.1f} gal"
        rh_f = "2.20 in"
        rh_r = "2.75 in"
        perch_f = "0.00 in"
        perch_r = "0.00 in"
    else:
        fuel_str = f"{min(45.0, round(car.tank_capacity_liters * 0.45, 1))} L"
        min_f = max(52.0, float(getattr(car, "min_front_rh_mm", 0.0)) + 3.5)
        min_r = max(68.0, float(getattr(car, "min_rear_rh_mm", 0.0)) + 4.0)
        rh_f = f"{min_f:.1f} mm"
        rh_r = f"{min_r:.1f} mm"
        perch_f = "0.00 mm"
        perch_r = "0.00 mm"

    if is_oval:
        return {
            "UpdateCount": 1,
            "Tires": {
                "LeftFront": {"ColdPressure": lf_str, "LastHotPressure": hot_l, "LastTempsOMI": "92C, 89C, 85C"},
                "RightFront": {"ColdPressure": rf_str, "LastHotPressure": hot_r, "LastTempsIMO": "104C, 99C, 93C"},
                "LeftRear": {"ColdPressure": lr_str, "LastHotPressure": hot_l, "LastTempsOMI": "90C, 88C, 86C"},
                "RightRear": {"ColdPressure": rr_str, "LastHotPressure": hot_r, "LastTempsIMO": "102C, 98C, 94C"},
            },
            "Chassis": {
                "Front": {
                    "NoseWeight": "50.6%",
                    "CrossWeight": "54.7%",
                    "FrontBrakeBias": f"{car.base_brake_bias:.1f}%",
                },
                "FrontArb": {"ArbArm": "P2"},
                "LeftFront": {"RideHeight": "65.4 mm", "ShockCollarOffset": "82 mm", "LsCompression": "5 clics", "LsRebound": "7 clics", "Camber": "+3.8 deg"},
                "RightFront": {"RideHeight": "73.0 mm", "ShockCollarOffset": "71 mm", "LsCompression": "5 clics", "LsRebound": "5 clics", "Camber": "-3.9 deg"},
                "LeftRear": {"ShockCollarOffset": "96 mm", "LsCompression": "7 clics", "LsRebound": "5 clics", "Camber": "+3.0 deg"},
                "RightRear": {"RideHeight": "70.8 mm", "ShockCollarOffset": "81 mm", "LsCompression": "5 clics", "LsRebound": "6 clics", "Camber": "-3.9 deg"},
                "Rear": {
                    "FuelLevel": fuel_str,
                    "ArbArm": "P3",
                    "DiffPreload": "14 Nm",
                },
            },
        }

    setup: Dict[str, Any] = {
        "UpdateCount": 1,
        "TiresAero": {
            "TireType": {"TireCompound": "Dry"},
            "LeftFrontTire": {
                "StartingPressure": lf_str,
                "LastHotPressure": hot_l,
                "LastTempsOMI": "91C, 87C, 82C",
            },
            "RightFrontTire": {
                "StartingPressure": rf_str,
                "LastHotPressure": hot_r,
                "LastTempsIMO": "82C, 86C, 90C",
            },
            "LeftRearTire": {
                "StartingPressure": lr_str,
                "LastHotPressure": hot_l,
                "LastTempsOMI": "93C, 89C, 85C",
            },
            "RightRearTire": {
                "StartingPressure": rr_str,
                "LastHotPressure": hot_r,
                "LastTempsIMO": "84C, 88C, 91C",
            },
        },
        "Chassis": {
            "Front": {
                "BrakePressureBias": f"{car.base_brake_bias:.1f}%",
                "ArbSetting": 3,
                "ToeIn": "-1.5 mm",
                "CrossWeight": "50.0%",
            },
            "LeftFront": {
                "RideHeight": rh_f,
                "Camber": "-3.5 deg",
            },
            "RightFront": {
                "RideHeight": rh_f,
                "Camber": "-3.5 deg",
            },
            "LeftRear": {
                "RideHeight": rh_r,
                "Camber": "-2.6 deg",
                "ToeIn": "+1.2 mm",
            },
            "RightRear": {
                "RideHeight": rh_r,
                "Camber": "-2.6 deg",
                "ToeIn": "+1.2 mm",
            },
            "Rear": {
                "FuelLevel": fuel_str,
                "ArbSetting": 3,
                "DiffPreload": "65 Nm",
            },
        },
        "Dampers": {
            "FrontDampers": {
                "LowSpeedCompressionDamping": "6 clics",
                "HighSpeedCompressionDamping": "7 clics",
                "LowSpeedReboundDamping": "7 clics",
                "HighSpeedReboundDamping": "7 clics",
            },
            "RearDampers": {
                "LowSpeedCompressionDamping": "6 clics",
                "HighSpeedCompressionDamping": "7 clics",
                "LowSpeedReboundDamping": "7 clics",
                "HighSpeedReboundDamping": "7 clics",
            },
        },
    }

    if car.category in ("Cup", "GT4", "Rookie/D"):
        for c_name in ("LeftFront", "RightFront", "LeftRear", "RightRear"):
            setup["Chassis"][c_name]["SpringPerchOffset"] = perch_f if "Front" in c_name else perch_r
    elif car.category in ("Prototype", "Formula"):
        setup["Chassis"]["Front"]["PushrodLengthOffset"] = perch_f
        setup["Chassis"]["Rear"]["PushrodLengthOffset"] = perch_r

    if car.has_aero:
        setup["TiresAero"]["AeroSettings"] = {"RearWingSetting": "5 deg"}
    if car.has_abs or car.has_tc:
        in_car: Dict[str, Any] = {}
        if car.has_abs:
            in_car["AbsSetting"] = 4
        if car.has_tc:
            in_car["TcSetting"] = 4
        setup["BrakesDriveUnit"] = {"InCarDials": in_car}

    return setup


class IRacingConnector:
    def __init__(self) -> None:
        self._ir = irsdk.IRSDK() if irsdk is not None else None
        self.force_mock: bool = False

        self._baseline_signature: str = ""
        self._last_was_modified: bool = False
        self._last_setup_without_uc: Dict[str, Any] = {}
        self.baseline_car_setup: Dict[str, Any] = {}

        default_mock = build_mock_garage_setup("ferrari296gt3", False, "spa")
        self.mock_state: Dict[str, Any] = {
            "car_path": "ferrari296gt3",
            "car_screen_name": "",
            "track_id": "spa",
            "track_display_override": "",
            "track_type": "road course",
            "track_length_km_override": 0.0,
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
            "best_lap_seconds": 0.0,
            "driver_est_lap_s": 0.0,
            "fuel_max_ltr": 0.0,
            "max_fuel_pct": 1.0,
            "official_race_laps": 0,
            "official_race_minutes": 0.0,
            "driver_passed_tech": 1,
            "car_setup": default_mock,
            "baseline_setup": copy.deepcopy(default_mock),
        }

    def reset_live_baseline_to_current(self) -> None:
        self._baseline_signature = ""
        self._last_was_modified = False

    def load_ibt_into_simulator(self, ibt_report: Dict[str, Any]) -> Dict[str, Any]:
        """Carga los datos reales completos de un archivo .ibt en el Simulador."""
        if ibt_report.get("car_path"):
            self.mock_state["car_path"] = str(ibt_report["car_path"])
        self.mock_state["car_screen_name"] = str(ibt_report.get("car_name") or "")
        if ibt_report.get("track_name"):
            t_len = float(ibt_report.get("track_length_km") or 4.5)
            t_type = str(ibt_report.get("track_type") or "road course")
            tprof = resolve_track_profile(
                ibt_report["track_name"],
                ibt_report.get("track_display", ""),
                t_len,
                int(ibt_report.get("altitude_m") or 150),
                t_type,
            )
            self.mock_state["track_id"] = tprof.track_id
            self.mock_state["track_display_override"] = str(ibt_report.get("track_display") or "")
            self.mock_state["track_type"] = t_type
            self.mock_state["track_length_km_override"] = t_len
        if ibt_report.get("track_temp_c") is not None:
            self.mock_state["track_temp_c"] = float(ibt_report["track_temp_c"])
        if ibt_report.get("track_wetness") is not None:
            self.mock_state["track_wetness"] = int(ibt_report["track_wetness"])
        self.mock_state["avg_fuel_per_lap_l"] = float(ibt_report.get("measured_fuel_per_lap_liters") or 0.0)
        self.mock_state["best_lap_seconds"] = float(ibt_report.get("best_lap_seconds") or 0.0)
        self.mock_state["driver_est_lap_s"] = float(ibt_report.get("driver_est_lap_s") or 0.0)
        self.mock_state["fuel_max_ltr"] = float(ibt_report.get("fuel_max_ltr") or 0.0)
        self.mock_state["max_fuel_pct"] = float(ibt_report.get("max_fuel_pct") or 1.0)
        self.mock_state["official_race_laps"] = int(ibt_report.get("official_race_laps") or 0)
        self.mock_state["official_race_minutes"] = float(ibt_report.get("official_race_minutes") or 0.0)
        self.mock_state["driver_passed_tech"] = int(ibt_report.get("driver_passed_tech", 1))
        if ibt_report.get("loaded_setup_name"):
            self.mock_state["loaded_setup_name"] = str(ibt_report["loaded_setup_name"])
        raw_cs = ibt_report.get("raw_car_setup")
        if isinstance(raw_cs, dict) and len(raw_cs) > 0:
            self.mock_state["car_setup"] = copy.deepcopy(raw_cs)
            self.mock_state["baseline_setup"] = copy.deepcopy(raw_cs)
        return self.get_session_snapshot()

    def update_mock_scenario(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        car_changed = "car_path" in patch and patch["car_path"] != self.mock_state["car_path"]
        track_changed = "track_id" in patch and patch["track_id"] != self.mock_state["track_id"]
        units_changed = "use_imperial_units" in patch and bool(patch["use_imperial_units"]) != bool(self.mock_state.get("use_imperial_units"))
        for key in (
            "car_path",
            "track_id",
            "track_type",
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

        if track_changed:
            tprof = TRACK_PROFILES.get(self.mock_state["track_id"]) or resolve_track_profile(self.mock_state["track_id"])
            self.mock_state["track_type"] = "super speedway" if (getattr(tprof, "is_oval", False) and tprof.length_km >= 3.8) else ("medium oval" if getattr(tprof, "is_oval", False) else "road course")
            self.mock_state["track_display_override"] = ""
            self.mock_state["track_length_km_override"] = 0.0
            self.mock_state["avg_fuel_per_lap_l"] = 0.0
            self.mock_state["best_lap_seconds"] = 0.0
            self.mock_state["driver_est_lap_s"] = 0.0
            self.mock_state["official_race_laps"] = 0
            self.mock_state["official_race_minutes"] = 0.0

        if car_changed:
            self.mock_state["car_screen_name"] = ""
            self.mock_state["fuel_max_ltr"] = 0.0
            self.mock_state["max_fuel_pct"] = 1.0
            self.mock_state["avg_fuel_per_lap_l"] = 0.0
            self.mock_state["best_lap_seconds"] = 0.0
            self.mock_state["driver_est_lap_s"] = 0.0

        if car_changed or track_changed or units_changed or patch.get("reset_garage"):
            fresh = build_mock_garage_setup(
                self.mock_state["car_path"],
                bool(self.mock_state.get("use_imperial_units", False)),
                self.mock_state["track_id"],
            )
            self.mock_state["car_setup"] = fresh
            self.mock_state["baseline_setup"] = copy.deepcopy(fresh)
            self.mock_state["driver_passed_tech"] = 1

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
            if hasattr(ctypes, "windll"):
                evt = ctypes.windll.kernel32.OpenEventW(0x00100000, False, "Local\\IRSDKDataValidEvent")
                if not evt:
                    return False
                ctypes.windll.kernel32.CloseHandle(evt)
            return bool(self._ir.startup())
        except Exception:
            return False

    def _read_full_car_setup_fallback(self) -> Dict[str, Any]:
        """Respaldo directo sobre mmap en caso de que CarSetup al final del YAML no termine en doble salto de linea."""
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
            session_info = self._ir["SessionInfo"] or {}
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
            raw_driver_setup_name = str(driver_info.get("DriverSetupName") or "setup_activo.sto").strip()
            clean_setup_origin = re.sub(
                r"^(?:modificado a partir de|id[eé]ntico a|modified from|identical to)\s+",
                "",
                raw_driver_setup_name,
                flags=re.IGNORECASE,
            ).strip()
            loaded_setup_name = os.path.basename(clean_setup_origin or raw_driver_setup_name)
            load_type_name = str(driver_info.get("DriverSetupLoadTypeName") or "").strip().lower()
            raw_is_mod = driver_info.get("DriverSetupIsModified")
            # Si la llave no existe en YAML, asumir True para JAMAS re-anclar la base en bucle al pulsar Aplicar
            is_setup_modified = bool(int(raw_is_mod)) if raw_is_mod is not None else True
            driver_passed_tech = driver_info.get("DriverSetupPassedTech")

            driver_est_lap_s = parse_float_from_unit(driver_info.get("DriverCarEstLapTime"), 0.0)
            if driver_est_lap_s <= 0:
                driver_est_lap_s = parse_float_from_unit(player_driver.get("CarClassEstLapTime"), 0.0)

            fuel_max_ltr = parse_float_from_unit(driver_info.get("DriverCarFuelMaxLtr"), 0.0)
            max_fuel_pct = parse_float_from_unit(driver_info.get("DriverCarMaxFuelPct"), 1.0)
            if max_fuel_pct <= 0:
                max_fuel_pct = 1.0
            elif max_fuel_pct > 1.0:
                max_fuel_pct = max_fuel_pct / 100.0

            weekend_opts = weekend.get("WeekendOptions") or {}
            is_fixed = bool(int(weekend_opts.get("IsFixedSetup", 0)))

            track_name = str(weekend.get("TrackName") or "track")
            track_display = str(weekend.get("TrackDisplayName") or track_name)
            track_config = str(weekend.get("TrackConfigName") or "")
            track_type = str(weekend.get("TrackType") or "road course")
            full_track_display = (
                f"{track_display} ({track_config})"
                if track_config and track_config.lower() not in track_display.lower()
                else track_display
            )
            track_len_km = parse_length_km(weekend.get("TrackLength", "4.5 km"))
            altitude_m = int(round(parse_float_from_unit(weekend.get("TrackAltitude", "150 m"), 150.0)))

            # CONGELAR BASELINE: solo capturar nueva base cuando cambia (carro, pista, origen de .sto)
            # o cuando el usuario pulsa 'Revertir' en el garaje (transicion 1 -> 0 con cambio real de valores).
            # Jamas sobrescribir la base al pulsar 'Aplicar' (UpdateCount sube, DriverSetupIsModified = 1).
            sig = f"{car_path}::{track_name}::{load_type_name}::{clean_setup_origin.lower()}"
            curr_no_uc = {k: v for k, v in car_setup.items() if k != "UpdateCount"} if isinstance(car_setup, dict) else {}
            values_changed_since_last = curr_no_uc != self._last_setup_without_uc
            reverted_in_garage = self._last_was_modified and (not is_setup_modified) and values_changed_since_last

            if isinstance(car_setup, dict) and len(car_setup) > 1:
                if sig != self._baseline_signature or not self.baseline_car_setup or reverted_in_garage:
                    self._baseline_signature = sig
                    self.baseline_car_setup = copy.deepcopy(car_setup)
                self._last_was_modified = is_setup_modified
                self._last_setup_without_uc = copy.deepcopy(curr_no_uc)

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
            if fuel_level is None or float(fuel_level) <= 0:
                fuel_raw_cs = find_fuel_raw_in_setup(car_setup)
                fuel_level = volume_to_liters(fuel_raw_cs) if fuel_raw_cs else 0.0

            best_lap_live = self._safe_var("LapBestLapTime")
            best_lap_s = round(float(best_lap_live), 2) if isinstance(best_lap_live, (int, float)) and best_lap_live > 15.0 else 0.0

            in_garage = bool(self._safe_var("IsInGarage") or not self._safe_var("IsOnTrack"))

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
            track_prof = resolve_track_profile(track_name, full_track_display, track_len_km, altitude_m, track_type)
            is_oval = is_oval_track_type(track_type, track_name, full_track_display) or bool(getattr(track_prof, "is_oval", False))
            oval_subtype = classify_oval_subtype(track_type, track_len_km) if is_oval else ""

            effective_tank = round(fuel_max_ltr * max_fuel_pct, 1) if fuel_max_ltr > 0 else car_prof.tank_capacity_liters
            race_fmt = extract_official_race_format(session_info)
            tech_state = inspect_car_setup_tech_and_heights(car_setup, driver_passed_tech)

            return {
                "source": "iracing_live",
                "connected": True,
                "in_garage": in_garage,
                "is_fixed_setup": is_fixed,
                "loaded_setup_name": loaded_setup_name,
                "setup_update_count": int(car_setup.get("UpdateCount", 0)) if isinstance(car_setup, dict) else 0,
                "race_format": race_fmt,
                "tech_state": tech_state,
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
                    "tank_capacity_liters": fuel_max_ltr if fuel_max_ltr > 0 else car_prof.tank_capacity_liters,
                    "max_fuel_pct": round(max_fuel_pct, 4),
                    "effective_max_fuel_liters": effective_tank,
                    "driver_est_lap_s": round(driver_est_lap_s, 2),
                    "default_series_minutes": int(getattr(car_prof, "default_series_minutes", 30)),
                    "quirks_es": car_prof.quirks_es,
                    "local_sto_files": list_local_sto_files(car_path),
                },
                "track": {
                    "track_id": track_prof.track_id,
                    "raw_track_name": track_name,
                    "name": full_track_display or track_prof.name,
                    "track_type": track_type,
                    "is_oval": is_oval,
                    "oval_subtype": oval_subtype,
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
                "telemetry": self._extract_tire_and_fuel_telemetry(
                    car_setup,
                    fuel_level,
                    0.0,
                    live_controls,
                    best_lap_s=best_lap_s,
                ),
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
        car_setup = copy.deepcopy(st["car_setup"])
        car_prof = resolve_car_profile(st["car_path"], st.get("car_screen_name", ""), car_setup)
        track_type = str(st.get("track_type") or "road course")
        t_len_override = float(st.get("track_length_km_override") or 0.0)
        track_prof = TRACK_PROFILES.get(st["track_id"]) or resolve_track_profile(
            st["track_id"],
            st.get("track_display_override", ""),
            t_len_override if t_len_override > 0 else 4.5,
            150,
            track_type,
        )
        wetness = int(st.get("track_wetness", 1))
        track_len_km = t_len_override if t_len_override > 0 else track_prof.length_km

        is_oval = is_oval_track_type(track_type, st["track_id"], st.get("track_display_override", "")) or bool(getattr(track_prof, "is_oval", False))
        oval_subtype = classify_oval_subtype(track_type, track_len_km) if is_oval else ""

        fuel_raw = find_fuel_raw_in_setup(car_setup) or "35.0 L"
        fuel_liters = volume_to_liters(fuel_raw)

        fuel_max_ltr = float(st.get("fuel_max_ltr") or 0.0) or car_prof.tank_capacity_liters
        max_fuel_pct = float(st.get("max_fuel_pct") or 1.0)
        if max_fuel_pct <= 0:
            max_fuel_pct = 1.0
        effective_tank = round(fuel_max_ltr * max_fuel_pct, 1)

        off_laps = int(st.get("official_race_laps") or 0)
        off_mins = float(st.get("official_race_minutes") or 0.0)
        race_fmt = {
            "official_race_laps": off_laps,
            "official_race_minutes": off_mins,
            "current_session_type": "Race" if (off_laps > 0 or off_mins > 0) else "Practice",
            "has_official_race": bool(off_laps > 0 or off_mins > 0),
        }
        tech_state = inspect_car_setup_tech_and_heights(car_setup, st.get("driver_passed_tech", 1))

        return {
            "source": "simulator",
            "connected": False,
            "in_garage": bool(st.get("in_garage", True)),
            "is_fixed_setup": bool(st.get("is_fixed_setup", False)),
            "use_imperial_units": bool(st.get("use_imperial_units", False)),
            "loaded_setup_name": str(st.get("loaded_setup_name", "baseline.sto")),
            "setup_update_count": int(car_setup.get("UpdateCount", 1)),
            "race_format": race_fmt,
            "tech_state": tech_state,
            "car": {
                "car_id": car_prof.car_id,
                "raw_car_path": st["car_path"],
                "name": st.get("car_screen_name") or car_prof.name,
                "category": car_prof.category,
                "layout": car_prof.layout,
                "has_aero": car_prof.has_aero,
                "has_abs": car_prof.has_abs,
                "has_tc": car_prof.has_tc,
                "has_wet_tire_compound": car_prof.has_wet_tire_compound,
                "tank_capacity_liters": fuel_max_ltr,
                "max_fuel_pct": round(max_fuel_pct, 4),
                "effective_max_fuel_liters": effective_tank,
                "driver_est_lap_s": round(float(st.get("driver_est_lap_s") or 0.0), 2),
                "default_series_minutes": int(getattr(car_prof, "default_series_minutes", 30)),
                "quirks_es": car_prof.quirks_es,
                "local_sto_files": list_local_sto_files(st["car_path"]),
            },
            "track": {
                "track_id": track_prof.track_id,
                "raw_track_name": st["track_id"],
                "name": st.get("track_display_override") or track_prof.name,
                "track_type": track_type,
                "is_oval": is_oval,
                "oval_subtype": oval_subtype,
                "length_km": track_len_km,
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
                best_lap_s=float(st.get("best_lap_seconds") or 0.0),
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
        best_lap_s: float = 0.0,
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
            "best_lap_seconds": round(float(best_lap_s or 0.0), 2),
            "tires": corners,
        }
