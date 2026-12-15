"""
Analizador Automático de Archivos de Telemetría de iRacing (`.ibt`).
Lee tanto los archivos `.ibt` locales en `Documents/iRacing/telemetry/` como archivos `.ibt`
subidos por el usuario o un amigo (grabados con `Alt + L` en iRacing).

Extrae:
1. El bloque `SessionInfo` YAML completo incrustado dentro del `.ibt` (Carro exacto, Pista, Clima y el `CarSetup` real completo con sus unidades exactas).
2. Telemetría a 60 Hz vuelta a vuelta:
   - Consumo real de combustible medido por vuelta válida
   - Mejor tiempo de vuelta y vueltas analizadas
   - Detección física de Subviraje en curva, Sobreviraje en salida, Bloqueo/ABS excesivo en frenada y Roce de piso (Bottoming) a alta velocidad.
"""

from __future__ import annotations
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

try:
    import irsdk  # type: ignore
except ImportError:  # pragma: no cover
    irsdk = None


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

    # Limpiar caracteres no imprimibles igual que pyirsdk
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    loader = getattr(irsdk, "CustomYamlSafeLoader", yaml.SafeLoader)
    try:
        parsed = yaml.load(text, Loader=loader)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def analyze_ibt_path(file_path: str) -> Dict[str, Any]:
    if irsdk is None:
        return {"ok": False, "message": "Librería pyirsdk no disponible."}
    path = Path(file_path)
    if not path.exists():
        return {"ok": False, "message": f"No existe el archivo: {file_path}"}

    ibt = irsdk.IBT()
    try:
        ibt.open(str(path))
        session_yaml = _extract_session_yaml_from_ibt(ibt)
        weekend = session_yaml.get("WeekendInfo") or {}
        driver_info = session_yaml.get("DriverInfo") or {}
        car_setup = session_yaml.get("CarSetup") or {}

        driver_idx = driver_info.get("DriverCarIdx", 0)
        player_driver = {}
        for d in driver_info.get("Drivers") or []:
            if d.get("CarIdx") == driver_idx:
                player_driver = d
                break

        car_path = str(player_driver.get("CarPath") or "")
        car_name = str(player_driver.get("CarScreenName") or car_path or "Carro en IBT")
        track_name = str(weekend.get("TrackName") or "")
        track_display = str(weekend.get("TrackDisplayName") or track_name or "Pista en IBT")
        setup_name = os.path.basename(str(driver_info.get("DriverSetupName") or "setup.sto"))

        var_names = set(ibt.var_headers_names or [])
        total_samples = ibt._disk_header.session_record_count if ibt._disk_header else 0

        speed = ibt.get_all("Speed") if "Speed" in var_names else []  # m/s
        throttle = ibt.get_all("Throttle") if "Throttle" in var_names else []
        brake = ibt.get_all("Brake") if "Brake" in var_names else []
        steer = ibt.get_all("SteeringWheelAngle") if "SteeringWheelAngle" in var_names else []  # rad
        yaw_rate = ibt.get_all("YawRate") if "YawRate" in var_names else []  # rad/s
        lat_accel = ibt.get_all("LatAccel") if "LatAccel" in var_names else []  # m/s^2
        fuel = ibt.get_all("FuelLevel") if "FuelLevel" in var_names else []
        laps = ibt.get_all("Lap") if "Lap" in var_names else []
        abs_active = ibt.get_all("ABSActive") if "ABSActive" in var_names else []
        track_temp_series = ibt.get_all("TrackTempCrew") if "TrackTempCrew" in var_names else (ibt.get_all("TrackTemp") if "TrackTemp" in var_names else [])
        wetness_series = ibt.get_all("TrackWetness") if "TrackWetness" in var_names else []

        # Alturas dinámicas para detectar bottoming (roce con el asfalto)
        cf_rh = ibt.get_all("CFSRideHeight") if "CFSRideHeight" in var_names else []
        lf_rh = ibt.get_all("LFrideHeight") if "LFrideHeight" in var_names else []

        avg_track_temp = round(sum(track_temp_series) / len(track_temp_series), 1) if track_temp_series else 26.0
        max_wetness = int(max(wetness_series)) if wetness_series else 0

        # 1. Consumo real de combustible por vuelta completa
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
            # Excluir primera y última vuelta parcial
            for lp in sorted_laps[1:-1]:
                used = lap_start_fuel[lp] - lap_end_fuel[lp]
                if 0.15 < used < 18.0:
                    fuel_per_lap_samples.append(used)

        measured_fuel_per_lap = (
            round(sum(fuel_per_lap_samples) / len(fuel_per_lap_samples), 2)
            if fuel_per_lap_samples
            else 0.0
        )

        # 2. Diagnóstico físico de manejo (muestreo rápido cada 3 ticks = 20 Hz)
        step = 3
        heavy_brake_frames = 0
        abs_frames = 0
        understeer_frames = 0
        corner_mid_frames = 0
        exit_oversteer_frames = 0
        corner_exit_frames = 0
        bottoming_hits = 0
        high_speed_frames = 0

        n = min(len(speed), total_samples)
        for i in range(0, n, step):
            spd = speed[i] or 0.0  # m/s
            if spd < 12.0:  # ignorar boxes / velocidad < 43 km/h
                continue

            brk = brake[i] if i < len(brake) else 0.0
            thr = throttle[i] if i < len(throttle) else 0.0
            st = abs(steer[i]) if i < len(steer) else 0.0
            yr = abs(yaw_rate[i]) if i < len(yaw_rate) else 0.0
            lat = abs(lat_accel[i]) if i < len(lat_accel) else 0.0

            # Frenada fuerte
            if brk > 0.45:
                heavy_brake_frames += 1
                if i < len(abs_active) and abs_active[i]:
                    abs_frames += 1

            # Vértice / mitad de curva (carga lateral significativa y poco pedal)
            if lat > 7.5 and spd > 18.0 and thr < 0.55 and brk < 0.35:
                corner_mid_frames += 1
                # Mucho ángulo de volante (> ~48 deg = 0.84 rad) para baja tasa de rotación = subviraje claro
                expected_yaw = lat / max(spd, 15.0)
                if st > 0.72 and yr < expected_yaw * 0.78:
                    understeer_frames += 1

            # Salida de curva acelerando con carga lateral
            if thr > 0.65 and lat > 6.5 and spd > 15.0:
                corner_exit_frames += 1
                expected_yaw = lat / max(spd, 15.0)
                # Pico de guiñada superior a la trayectoria circular o contravolante rápido
                if yr > expected_yaw * 1.32:
                    exit_oversteer_frames += 1

            # Roce de piso a alta velocidad (> 160 km/h = 44.4 m/s)
            if spd > 44.4:
                high_speed_frames += 1
                rh_m = None
                if i < len(cf_rh) and cf_rh[i] is not None:
                    rh_m = cf_rh[i]
                elif i < len(lf_rh) and lf_rh[i] is not None:
                    rh_m = lf_rh[i]
                if rh_m is not None and 0.0 <= rh_m < 0.004:  # < 4 mm del suelo
                    bottoming_hits += 1

        detected_symptoms: List[str] = []
        findings_es: List[str] = []

        abs_ratio = (abs_frames / heavy_brake_frames) if heavy_brake_frames > 20 else 0.0
        if abs_ratio > 0.42:
            detected_symptoms.append("brake_lockup")
            findings_es.append(
                f"Frenada: El ABS saltó en el {abs_ratio * 100:.0f}% de tus frenadas fuertes (exceso de bloqueo o reparto descompensado)."
            )

        us_ratio = (understeer_frames / corner_mid_frames) if corner_mid_frames > 30 else 0.0
        if us_ratio > 0.22:
            detected_symptoms.append("mid_understeer")
            findings_es.append(
                f"Mitad de curva: Se detectó subviraje en el {us_ratio * 100:.0f}% de los apoyos medios (exceso de volante sin rotación)."
            )

        os_ratio = (exit_oversteer_frames / corner_exit_frames) if corner_exit_frames > 25 else 0.0
        if os_ratio > 0.16:
            detected_symptoms.append("exit_oversteer")
            findings_es.append(
                f"Salida de curva: Se detectaron latigazos/sobreviraje al acelerar ({os_ratio * 100:.0f}% de las salidas fuertes)."
            )

        bot_ratio = (bottoming_hits / high_speed_frames) if high_speed_frames > 40 else 0.0
        if bot_ratio > 0.08:
            detected_symptoms.append("kerb_bounce")
            findings_es.append(
                f"Altura / Piso: El splitter tocó el asfalto (<4 mm) en el {bot_ratio * 100:.0f}% de las zonas de alta velocidad."
            )

        if not findings_es:
            findings_es.append(
                "Balance limpio y controlado en los canales de frenada, rotación y alturas durante las vueltas grabadas."
            )

        total_laps_seen = len(set(lp for lp in laps if lp and lp > 0)) if laps else 0

        return {
            "ok": True,
            "filename": path.name,
            "car_path": car_path,
            "car_name": car_name,
            "track_name": track_name,
            "track_display": track_display,
            "loaded_setup_name": setup_name,
            "track_temp_c": avg_track_temp,
            "track_wetness": max_wetness,
            "laps_recorded": total_laps_seen,
            "duration_seconds": round(total_samples / 60.0, 0),
            "measured_fuel_per_lap_liters": measured_fuel_per_lap,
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
