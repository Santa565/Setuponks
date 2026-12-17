"""
Analizador Automatico de Archivos de Telemetria de iRacing (`.ibt`).
Extrae:
1. Bloque `SessionInfo` YAML real (Carro, Pista, TrackType Oval/Road, Clima, Limites BoP de combustible,
   Formato oficial de carrera, estado de Inspeccion Tecnica y `CarSetup` en espanol o ingles).
2. Canales a 60 Hz:
   - Consumo real medido por vuelta valida, mejor vuelta e incidentes
   - Presiones maximas reales en caliente (`LFpressure`..`RRpressure`) y temperaturas de carcasa (`LFtempCM`..`RRtempCM`)
   - Bloqueos de rueda sin ABS (`LFspeed`/`LRspeed` vs `Speed`), exceso de ABS (`BrakeABSactive`),
     subviraje en curva media, sobreviraje en salida y roce de piso/difusor (`CFSRrideHeight`, `LRrideHeight`).
"""

from __future__ import annotations
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List
import yaml

try:
    import irsdk  # type: ignore
except ImportError:  # pragma: no cover
    irsdk = None

from iracing_connector import (
    extract_official_race_format,
    find_corner_dict_in_setup,
    is_oval_track_type,
    parse_float_from_unit,
    parse_length_km,
)


def get_iracing_telemetry_dir() -> Path:
    return Path(os.path.expanduser("~")) / "Documents" / "iRacing" / "telemetry"


def list_local_ibt_files(limit: int = 15) -> List[Dict[str, Any]]:
    tdir = get_iracing_telemetry_dir()
    if not tdir.exists():
        return []
    files = sorted(tdir.glob("*.ibt"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    result = []
    for p in files:
        stat = p.stat()
        result.append({
            "filename": p.name,
            "full_path": str(p),
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
        })
    return result


def _extract_session_yaml_from_ibt(ibt_obj: Any) -> Dict[str, Any]:
    header = getattr(ibt_obj, "_header", None)
    shared_mem = getattr(ibt_obj, "_shared_mem", None)
    if not header or not shared_mem:
        return {}
    start = header.session_info_offset
    end = start + header.session_info_len
    raw_bytes = shared_mem[start:end].rstrip(b"\x00")
    try:
        text = raw_bytes.decode("utf-8", errors="replace")
    except Exception:
        text = raw_bytes.decode("cp1252", errors="replace")

    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    loader = getattr(irsdk, "CustomYamlSafeLoader", yaml.SafeLoader)
    try:
        parsed = yaml.load(text, Loader=loader)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def analyze_ibt_path(file_path: str) -> Dict[str, Any]:
    if irsdk is None:
        return {"ok": False, "message": "Libreria pyirsdk no disponible."}
    path = Path(file_path)
    if not path.exists():
        return {"ok": False, "message": f"No existe el archivo: {file_path}"}

    ibt = irsdk.IBT()
    try:
        ibt.open(str(path))
        session_yaml = _extract_session_yaml_from_ibt(ibt)
        weekend = session_yaml.get("WeekendInfo") or {}
        driver_info = session_yaml.get("DriverInfo") or {}
        session_info = session_yaml.get("SessionInfo") or {}
        car_setup = session_yaml.get("CarSetup") or {}

        driver_idx = driver_info.get("DriverCarIdx", 0)
        player_driver: Dict[str, Any] = {}
        for d in driver_info.get("Drivers") or []:
            if d.get("CarIdx") == driver_idx:
                player_driver = d
                break

        car_path = str(player_driver.get("CarPath") or "")
        car_name = str(player_driver.get("CarScreenName") or car_path or "Vehiculo")
        track_name = str(weekend.get("TrackName") or "")
        track_display = str(weekend.get("TrackDisplayName") or track_name or "Circuito")
        track_config = str(weekend.get("TrackConfigName") or "")
        full_track_display = (
            f"{track_display} ({track_config})"
            if track_config and track_config.lower() not in track_display.lower()
            else track_display
        )
        track_type = str(weekend.get("TrackType") or "road course")
        track_len_km = parse_length_km(weekend.get("TrackLength", "4.5 km"))
        altitude_m = int(round(parse_float_from_unit(weekend.get("TrackAltitude", "150 m"), 150.0)))
        is_oval = is_oval_track_type(track_type, track_name, full_track_display)

        driver_est_lap_s = parse_float_from_unit(driver_info.get("DriverCarEstLapTime"), 0.0)
        if driver_est_lap_s <= 0:
            driver_est_lap_s = parse_float_from_unit(player_driver.get("CarClassEstLapTime"), 0.0)

        fuel_max_ltr = parse_float_from_unit(driver_info.get("DriverCarFuelMaxLtr"), 0.0)
        max_fuel_pct = parse_float_from_unit(driver_info.get("DriverCarMaxFuelPct"), 1.0)
        if max_fuel_pct <= 0:
            max_fuel_pct = 1.0
        elif max_fuel_pct > 1.0:
            max_fuel_pct = max_fuel_pct / 100.0

        driver_passed_tech = int(driver_info.get("DriverSetupPassedTech", 1))
        race_fmt = extract_official_race_format(session_info)

        setup_name = os.path.basename(str(driver_info.get("DriverSetupName") or "setup.sto"))

        var_names = set(ibt.var_headers_names or [])
        total_samples = ibt._disk_header.session_record_count if ibt._disk_header else 0

        speed = ibt.get_all("Speed") if "Speed" in var_names else []
        throttle = ibt.get_all("Throttle") if "Throttle" in var_names else []
        brake = ibt.get_all("Brake") if "Brake" in var_names else []
        steer = ibt.get_all("SteeringWheelAngle") if "SteeringWheelAngle" in var_names else []
        yaw_rate = ibt.get_all("YawRate") if "YawRate" in var_names else []
        lat_accel = ibt.get_all("LatAccel") if "LatAccel" in var_names else []
        fuel = ibt.get_all("FuelLevel") if "FuelLevel" in var_names else []
        laps = ibt.get_all("Lap") if "Lap" in var_names else []

        abs_key = "BrakeABSactive" if "BrakeABSactive" in var_names else ("ABSActive" if "ABSActive" in var_names else "")
        abs_active = ibt.get_all(abs_key) if abs_key else []

        lf_spd = ibt.get_all("LFspeed") if "LFspeed" in var_names else []
        rf_spd = ibt.get_all("RFspeed") if "RFspeed" in var_names else []
        lr_spd = ibt.get_all("LRspeed") if "LRspeed" in var_names else []
        rr_spd = ibt.get_all("RRspeed") if "RRspeed" in var_names else []

        track_temp_series = (
            ibt.get_all("TrackTempCrew")
            if "TrackTempCrew" in var_names
            else (ibt.get_all("TrackTemp") if "TrackTemp" in var_names else [])
        )
        wetness_series = ibt.get_all("TrackWetness") if "TrackWetness" in var_names else []

        cfs_key = "CFSRrideHeight" if "CFSRrideHeight" in var_names else ("CFSRideHeight" if "CFSRideHeight" in var_names else "")
        cf_rh = ibt.get_all(cfs_key) if cfs_key else []
        lr_rh = ibt.get_all("LRrideHeight") if "LRrideHeight" in var_names else []
        rr_rh = ibt.get_all("RRrideHeight") if "RRrideHeight" in var_names else []

        incidents = ibt.get_all("PlayerCarMyIncidentCount") if "PlayerCarMyIncidentCount" in var_names else []
        inc_delta = int(incidents[-1] - incidents[0]) if len(incidents) >= 2 else 0

        min_valid_lap = 12.0 if is_oval else 20.0
        best_laps = [v for v in (ibt.get_all("LapBestLapTime") if "LapBestLapTime" in var_names else []) if v and v > min_valid_lap]
        best_lap_s = round(min(best_laps), 2) if best_laps else 0.0

        # Presiones y temperaturas reales alcanzadas en pista
        hot_pressures: Dict[str, float] = {}
        peak_temps: Dict[str, float] = {}
        for c_short, c_full in (("LF", "LeftFront"), ("RF", "RightFront"), ("LR", "LeftRear"), ("RR", "RightRear")):
            p_vals = [v for v in (ibt.get_all(f"{c_short}pressure") if f"{c_short}pressure" in var_names else []) if v and v > 90]
            t_vals = [v for v in (ibt.get_all(f"{c_short}tempCM") if f"{c_short}tempCM" in var_names else []) if v and v > 15]
            if p_vals:
                hot_pressures[c_full] = round(max(p_vals), 1)
            if t_vals:
                peak_temps[c_full] = round(max(t_vals), 1)

        avg_track_temp = (
            round(sum(track_temp_series) / len(track_temp_series), 1)
            if track_temp_series
            else round(parse_float_from_unit(weekend.get("TrackSurfaceTemp"), 26.0), 1)
        )
        max_wetness = int(max(wetness_series)) if wetness_series else 1

        # 1. Consumo real de combustible por vuelta
        fuel_per_lap_samples: List[float] = []
        if laps and fuel and len(laps) == len(fuel):
            lap_start_fuel: Dict[int, float] = {}
            lap_end_fuel: Dict[int, float] = {}
            for lp, fl in zip(laps, fuel):
                if lp is None or fl is None or lp <= 0:
                    continue
                if lp not in lap_start_fuel:
                    lap_start_fuel[lp] = fl
                lap_end_fuel[lp] = fl
            sorted_laps = sorted(lap_start_fuel.keys())
            for lp in sorted_laps[1:-1]:
                used = lap_start_fuel[lp] - lap_end_fuel[lp]
                if 0.15 < used < 25.0:
                    fuel_per_lap_samples.append(used)

        measured_fuel_per_lap = (
            round(sum(fuel_per_lap_samples) / len(fuel_per_lap_samples), 2)
            if fuel_per_lap_samples
            else 0.0
        )

        # 2. Diagnostico fisico de manejo (20 Hz)
        step = 3
        heavy_brake_frames = 0
        abs_frames = 0
        front_lock_frames = 0
        rear_lock_frames = 0
        understeer_frames = 0
        corner_mid_frames = 0
        exit_oversteer_frames = 0
        corner_exit_frames = 0
        bottoming_hits = 0
        high_speed_frames = 0

        n = min(len(speed), total_samples)
        for i in range(0, n, step):
            spd = speed[i] or 0.0
            if spd < 14.0:
                continue

            brk = brake[i] if i < len(brake) else 0.0
            thr = throttle[i] if i < len(throttle) else 0.0
            st = abs(steer[i]) if i < len(steer) else 0.0
            yr = abs(yaw_rate[i]) if i < len(yaw_rate) else 0.0
            lat = abs(lat_accel[i]) if i < len(lat_accel) else 0.0

            if brk > 0.30:
                heavy_brake_frames += 1
                if i < len(abs_active) and abs_active[i]:
                    abs_frames += 1
                if i < len(lf_spd) and i < len(rf_spd):
                    if min(lf_spd[i], rf_spd[i]) < spd * 0.72:
                        front_lock_frames += 1
                if i < len(lr_spd) and i < len(rr_spd):
                    if min(lr_spd[i], rr_spd[i]) < spd * 0.72:
                        rear_lock_frames += 1

            if lat > 7.5 and spd > 18.0 and thr < 0.55 and brk < 0.35:
                corner_mid_frames += 1
                expected_yaw = lat / max(spd, 15.0)
                if st > 0.72 and yr < expected_yaw * 0.78:
                    understeer_frames += 1

            if thr > 0.65 and lat > 6.5 and spd > 15.0:
                corner_exit_frames += 1
                expected_yaw = lat / max(spd, 15.0)
                if yr > expected_yaw * 1.32:
                    exit_oversteer_frames += 1

            if spd > 48.0:
                high_speed_frames += 1
                min_rh = 1.0
                if i < len(cf_rh) and cf_rh[i] is not None and cf_rh[i] >= 0:
                    min_rh = min(min_rh, cf_rh[i])
                if i < len(lr_rh) and lr_rh[i] is not None and lr_rh[i] >= 0:
                    min_rh = min(min_rh, lr_rh[i])
                if i < len(rr_rh) and rr_rh[i] is not None and rr_rh[i] >= 0:
                    min_rh = min(min_rh, rr_rh[i])
                if min_rh < 0.0025:
                    bottoming_hits += 1

        detected_symptoms: List[str] = []
        findings_es: List[str] = []
        total_laps_seen = len(set(lp for lp in laps if lp and lp > 0)) if laps else 0

        if peak_temps and total_laps_seen >= 2:
            avg_peak_t = sum(peak_temps.values()) / len(peak_temps)
            avg_hot_p = sum(hot_pressures.values()) / len(hot_pressures) if hot_pressures else 0.0
            if avg_peak_t < 70.0 and not is_oval:
                findings_es.append(
                    f"Neumaticos frios: temperatura maxima de carcasa {avg_peak_t:.1f} °C y presion caliente {avg_hot_p:.1f} kPa "
                    f"(asfalto a {avg_track_temp:.1f} °C). Conviene subir presiones iniciales para meter calor a la goma."
                )
            elif avg_peak_t > (112.0 if is_oval else 98.0):
                detected_symptoms.append("tires_overheating")
                findings_es.append(
                    f"Sobrecalentamiento de neumaticos: {avg_peak_t:.1f} °C en carcasa. Ajustamos presiones y balance para cuidar goma."
                )

        if rear_lock_frames >= 25:
            detected_symptoms.append("entry_oversteer")
            findings_es.append(
                f"Bloqueo trasero en frenada detectado ({rear_lock_frames * step / 60.0:.1f} s acumulados): "
                "critico en carros sin ABS porque provoca trompos al frenar; adelantamos el Brake Bias."
            )
        elif front_lock_frames >= 30:
            detected_symptoms.append("brake_lockup")
            findings_es.append(
                f"Bloqueo delantero en frenada ({front_lock_frames * step / 60.0:.1f} s acumulados): "
                "frena con neumaticos calientes o reduce levemente el pico inicial de pedal."
            )

        abs_ratio = (abs_frames / heavy_brake_frames) if heavy_brake_frames > 20 else 0.0
        if abs_ratio > 0.42:
            if "brake_lockup" not in detected_symptoms:
                detected_symptoms.append("brake_lockup")
            findings_es.append(
                f"ABS intrusivo en el {abs_ratio * 100:.0f}% de las frenadas fuertes."
            )

        us_ratio = (understeer_frames / corner_mid_frames) if corner_mid_frames > 30 else 0.0
        if us_ratio > 0.22:
            detected_symptoms.append("mid_understeer")
            findings_es.append(
                f"Subviraje en mitad de curva ({us_ratio * 100:.0f}% de los apoyos medios)."
            )

        os_ratio = (exit_oversteer_frames / corner_exit_frames) if corner_exit_frames > 25 else 0.0
        if os_ratio > 0.16:
            detected_symptoms.append("exit_oversteer")
            findings_es.append(
                f"Sobreviraje / perdida de traccion saliendo de curva ({os_ratio * 100:.0f}% de las salidas)."
            )

        bot_ratio = (bottoming_hits / high_speed_frames) if high_speed_frames > 40 else 0.0
        if bot_ratio > 0.04 and not is_oval:
            detected_symptoms.append("kerb_bounce")
            findings_es.append(
                f"Roce contra el suelo (bottoming < 2.5 mm) a alta velocidad en el {bot_ratio * 100:.1f}% de las rectas."
            )

        if inc_delta > 0:
            findings_es.append(f"Incidentes registrados en el stint: {inc_delta}x.")

        if not findings_es:
            findings_es.append(
                "Conduccion limpia y estable sin bloqueos ni perdidas de control en las vueltas registradas."
            )

        # Inyectar presiones calientes reales medidas en cualquier variante de esquina de CarSetup
        if isinstance(car_setup, dict) and hot_pressures:
            for ck, hp in hot_pressures.items():
                _, cdict = find_corner_dict_in_setup(car_setup, ck)
                if isinstance(cdict, dict) and cdict:
                    cdict["LastHotPressure"] = f"{int(round(hp))} kPa"

        return {
            "ok": True,
            "filename": path.name,
            "car_path": car_path,
            "car_name": car_name,
            "track_name": track_name,
            "track_display": full_track_display,
            "track_type": track_type,
            "is_oval": is_oval,
            "track_length_km": track_len_km,
            "altitude_m": altitude_m,
            "driver_est_lap_s": round(driver_est_lap_s, 2),
            "fuel_max_ltr": fuel_max_ltr,
            "max_fuel_pct": round(max_fuel_pct, 4),
            "official_race_laps": race_fmt["official_race_laps"],
            "official_race_minutes": race_fmt["official_race_minutes"],
            "driver_passed_tech": driver_passed_tech,
            "loaded_setup_name": setup_name,
            "track_temp_c": avg_track_temp,
            "track_wetness": max_wetness,
            "laps_recorded": total_laps_seen,
            "best_lap_seconds": best_lap_s,
            "incidents_delta": inc_delta,
            "duration_seconds": round(total_samples / 60.0, 0),
            "measured_fuel_per_lap_liters": measured_fuel_per_lap,
            "hot_pressures_kpa": hot_pressures,
            "peak_temps_c": peak_temps,
            "detected_symptoms": detected_symptoms,
            "findings_es": findings_es,
            "car_setup_keys": list(car_setup.keys()) if isinstance(car_setup, dict) else [],
            "raw_car_setup": car_setup if isinstance(car_setup, dict) else {},
        }
    except Exception as exc:
        return {"ok": False, "message": f"Error leyendo archivo .ibt: {exc}"}
    finally:
        try:
            ibt.close()
        except Exception:
            pass


def analyze_uploaded_ibt_bytes(file_bytes: bytes, original_name: str) -> Dict[str, Any]:
    with tempfile.NamedTemporaryFile(suffix=".ibt", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name
    try:
        res = analyze_ibt_path(tmp_path)
        res["filename"] = original_name
        return res
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
