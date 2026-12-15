"""
Motor de Ingeniería Física y Comodidad del Piloto para Setuponks (v1.1.0).
Mejoras clave:
1. Compatibilidad total con unidades Imperiales (`psi`, `gal`, `in`, `ft-lbs`) y Métricas (`kPa`, `bar`, `L`, `mm`, `Nm`).
2. Lectura real de las llaves existentes en `CarSetup` de cualquier carro + fusión con `dcBrakeBias`/`dcTractionControl`/`dcABS` en vivo.
3. Ajustes relativos al setup base real cargado por el jugador (nunca inventa alturas o barras imposibles para ese carro).
4. Etiquetas de acción directas (`action_es`, `garage_location_es`) para eliminar cualquier confusión entre valores actuales y objetivos.
"""

from __future__ import annotations
import math
import re
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple

from iracing_connector import (
    find_corner_dict_in_setup,
    parse_float_from_unit,
    pressure_to_kpa,
    volume_to_liters,
)
from knowledge_base import CarProfile, TrackProfile, resolve_car_profile, resolve_track_profile


SYMPTOM_CATALOG_ES: Dict[str, Dict[str, str]] = {
    "entry_understeer": {
        "label": "No entra a la curva (Subviraje al entrar)",
        "phase": "Entrada",
        "description": "Giras el volante entrando a la curva pero la trompa sigue derecho hacia afuera.",
    },
    "entry_oversteer": {
        "label": "Se va la cola frenando (Sobreviraje en entrada)",
        "phase": "Entrada",
        "description": "Al frenar y empezar a doblar sientes que la parte trasera quiere adelantarte.",
    },
    "mid_understeer": {
        "label": "Empuja de frente en el vértice (Mitad de curva)",
        "phase": "Medio",
        "description": "En el centro de la curva tienes que girar demasiado el volante y esperar para dar gas.",
    },
    "exit_oversteer": {
        "label": "Patina o trompea al acelerar (Salida)",
        "phase": "Salida",
        "description": "Apenas pisas el acelerador saliendo de curvas lentas o medias, la cola patina.",
    },
    "kerb_bounce": {
        "label": "Rebota o escupe en pianos y baches",
        "phase": "Chasis",
        "description": "Al atacar los pianos el carro pierde contacto y te descoloca.",
    },
    "brake_lockup": {
        "label": "Bloqueo de frenos / ABS intrusivo",
        "phase": "Frenada",
        "description": "Cuesta parar el carro en línea recta o bloqueas neumáticos fácilmente.",
    },
    "slow_straights": {
        "label": "Falta velocidad punta en rectas",
        "phase": "Aero",
        "description": "Sientes mucho freno aerodinámico (drag) y te adelantan con facilidad en recta.",
    },
    "tires_overheating": {
        "label": "Neumáticos se derriten tras pocas vueltas",
        "phase": "Desgaste",
        "description": "El carro empieza rápido pero a las 5-6 vueltas resbala por exceso de temperatura.",
    },
}

WORD_STIFFNESS_SCALE_EN = ["Unhooked", "Soft", "Medium", "Firm", "Stiff"]
WORD_STIFFNESS_SCALE_ES = ["Desconectada", "Fina", "Blanda", "Media", "Firme", "Gruesa", "Dura"]
ARB_PAIR_SCALE = ["1-1", "2-1", "2-2", "3-2", "3-3", "4-3", "4-4", "5-4", "5-5", "6-5", "6-6"]


@dataclass
class DriverComfortProfile:
    balance_style: str = "safe"  # "safe" | "balanced" | "agile"
    kerb_absorption: str = "normal"  # "soft" | "normal" | "stiff"
    brake_stability: str = "high_stability"  # "high_stability" | "normal" | "trail_rotation"
    session_goal: str = "sprint"  # "qualy" | "sprint" | "endurance"
    race_minutes: int = 25
    formation_lap: bool = True
    active_symptoms: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def kpa_to_psi(kpa: float) -> float:
    return round(kpa / 6.89476, 1)


def find_garage_key(
    tree: Dict[str, Any],
    candidate_keys: Tuple[str, ...],
    section_hint: Optional[str] = None,
    substring_match: bool = False,
    exclude_sections: Tuple[str, ...] = ("aerobalancecalc", "calculator"),
) -> Tuple[Optional[List[str]], Optional[Any]]:
    matches: List[Tuple[List[str], Any]] = []
    lower_candidates = tuple(k.lower() for k in candidate_keys)
    excl_low = tuple(e.lower() for e in exclude_sections)

    def _walk(node: Any, path: List[str]) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if any(ex in str(k).lower() for ex in excl_low):
                    continue
                next_path = path + [str(k)]
                if isinstance(v, dict):
                    _walk(v, next_path)
                else:
                    kl = str(k).lower()
                    if kl in lower_candidates or (substring_match and any(c in kl for c in lower_candidates)):
                        matches.append((next_path, v))

    _walk(tree, [])
    if not matches:
        return None, None
    # Respetar el orden de prioridad de candidate_keys
    for cand in lower_candidates:
        cand_matches = [
            (p, v) for (p, v) in matches
            if p[-1].lower() == cand or (substring_match and cand in p[-1].lower())
        ]
        if not cand_matches:
            continue
        if section_hint:
            hint_low = section_hint.lower()
            for p, v in cand_matches:
                if any(hint_low in seg.lower() for seg in p[:-1]):
                    return p, v
        return cand_matches[0]
    return matches[0]


def get_value_at_path(tree: Dict[str, Any], path: Optional[List[str]]) -> Any:
    if not path or not isinstance(tree, dict):
        return None
    node: Any = tree
    for seg in path:
        if not isinstance(node, dict) or seg not in node:
            return None
        node = node[seg]
    return node


GARAGE_SEGMENT_ES: Dict[str, str] = {
    "tiresaero": "NEUMÁTICOS/AERODINÁMICA",
    "tires": "NEUMÁTICOS",
    "tiretype": "Tipo de neumático",
    "leftfront": "Parte Delantera Izquierda",
    "leftfronttire": "Parte Delantera Izquierda",
    "lf": "Parte Delantera Izquierda",
    "rightfront": "Delantero Derecho",
    "rightfronttire": "Delantero Derecho",
    "rf": "Delantero Derecho",
    "leftrear": "Parte Trasera Izquierda",
    "leftreartire": "Parte Trasera Izquierda",
    "lr": "Parte Trasera Izquierda",
    "rightrear": "Trasero Derecho",
    "rightreartire": "Trasero Derecho",
    "rr": "Trasero Derecho",
    "aerosettings": "Ajustes aerodinámicos",
    "chassis": "CHASIS",
    "front": "Parte Delantera",
    "rear": "Trasera",
    "incardials": "En cabina / Frenos",
    "brakesdriveunit": "FRENOS/UNIDAD MOTRIZ",
    "drivetrain": "FRENOS/UNIDAD MOTRIZ",
    "differential": "Especificaciones del diferencial trasero",
    "suspension": "CHASIS",
}


def format_location_es(path: Optional[List[str]], fallback: str) -> str:
    if not path or len(path) < 2:
        return fallback
    translated = [GARAGE_SEGMENT_ES.get(seg.lower(), seg) for seg in path[:-1]]
    return " › ".join(translated)


IRACING_PRESSURE_STEP_KPA = 6.89476 * 0.5  # 0.5 psi = 3.44738 kPa (salto físico real de 3-4 kPa en el garaje de iRacing)


def snap_kpa_to_iracing_step(target_kpa: float, min_cold_kpa: float) -> float:
    """
    Ajusta cualquier presión objetivo al escalón real de 0.5 psi (3.44738 kPa) que permite iRacing
    (ej: 152, 155, 159, 162, 165, 169, 172, 176, 179, 183, 186 kPa), respetando el mínimo legal del carro.
    """
    min_steps = math.ceil((min_cold_kpa - 0.4) / IRACING_PRESSURE_STEP_KPA)
    steps = max(min_steps, int(round(target_kpa / IRACING_PRESSURE_STEP_KPA)))
    return round(steps * IRACING_PRESSURE_STEP_KPA, 2)


def detect_pressure_unit(raw_val: Any) -> str:
    txt = str(raw_val or "").lower()
    num = parse_float_from_unit(txt, 155.0)
    if "psi" in txt or (0 < num < 65.0 and "bar" not in txt and "kpa" not in txt):
        return "psi"
    if "bar" in txt or (0 < num < 5.5):
        return "bar"
    return "kPa"


def format_pressure_in_unit(target_kpa: float, unit: str) -> str:
    if unit == "psi":
        psi_half = round((target_kpa / 6.89476) * 2.0) / 2.0
        return f"{psi_half:.1f} psi"
    if unit == "bar":
        return f"{target_kpa / 100.0:.2f} bar"
    return f"{int(round(target_kpa))} kPa"


def build_pressure_clicks_action(curr_kpa: float, target_kpa: float, unit: str) -> str:
    clicks = int(round((target_kpa - curr_kpa) / IRACING_PRESSURE_STEP_KPA))
    if clicks == 0:
        return "Listo"
    plural = "clic" if abs(clicks) == 1 else "clics"
    direction = "Subir" if clicks > 0 else "Bajar"
    if unit == "psi":
        delta_psi = clicks * 0.5
        return f"{direction} {clicks:+d} {plural} ({delta_psi:+.1f} psi)"
    if unit == "bar":
        delta_bar = (int(round(target_kpa)) - int(round(curr_kpa))) / 100.0
        return f"{direction} {clicks:+d} {plural} ({delta_bar:+.2f} bar)"
    delta_kpa = int(round(target_kpa)) - int(round(curr_kpa))
    return f"{direction} {clicks:+d} {plural} ({delta_kpa:+d} kPa)"


def build_numeric_action_label(curr_num: float, target_num: float, unit_suffix: str, decimals: int = 1) -> str:
    diff = target_num - curr_num
    fmt = f"{{:+.{decimals}f}}" if decimals > 0 else "{:+d}"
    val_str = fmt.format(diff if decimals > 0 else int(round(diff)))
    if diff > 0:
        return f"Subir {val_str}{unit_suffix}"
    return f"Bajar {val_str}{unit_suffix}"


def estimate_lap_time_seconds(car: CarProfile, track: TrackProfile, wetness: int) -> float:
    avg_speeds_kmh = {
        "Rookie/D": 144.0,
        "GT4": 164.0,
        "GT3": 184.0,
        "Cup": 178.0,
        "GTE": 192.0,
        "Formula": 180.0,
        "Prototype": 206.0,
        "Dynamic": 168.0,
    }
    speed = avg_speeds_kmh.get(car.category, 168.0)
    if track.downforce_level == "ultra_low":
        speed *= 1.12
    elif track.downforce_level == "high":
        speed *= 0.93
    if wetness >= 4:
        speed *= max(0.82, 1.0 - 0.025 * wetness)
    return round((track.length_km / max(80.0, speed)) * 3600.0, 1)


class SetupEngineerEngine:
    def generate_plan(
        self,
        snapshot: Dict[str, Any],
        comfort: DriverComfortProfile,
    ) -> Dict[str, Any]:
        raw_setup: Dict[str, Any] = snapshot.get("raw_car_setup") or {}
        base_setup: Dict[str, Any] = snapshot.get("baseline_car_setup") or raw_setup
        live_controls: Dict[str, Any] = snapshot.get("live_controls") or {}
        is_live_iracing = snapshot.get("source") == "iracing_live"

        car_info = snapshot.get("car") or {}
        track_info = snapshot.get("track") or {}
        cond = snapshot.get("conditions") or {}
        telemetry = snapshot.get("telemetry") or {}
        is_fixed = bool(snapshot.get("is_fixed_setup", False))

        car = resolve_car_profile(
            car_info.get("raw_car_path") or car_info.get("car_id", ""),
            car_info.get("name", ""),
            raw_setup,
        )
        track = resolve_track_profile(
            track_info.get("track_id", ""),
            track_info.get("name", ""),
            float(track_info.get("length_km", 4.5)),
            int(track_info.get("altitude_m", 150)),
        )

        track_temp = float(cond.get("track_temp_c", 26.0))
        wind_kmh = float(cond.get("wind_speed_kmh", 0.0))
        wetness = int(cond.get("track_wetness", 1))
        symptoms = set(comfort.active_symptoms or [])
        is_esports = comfort.balance_style in ("esports", "agile")

        # En irsdk.TrackWetness: 4 = Lightly Wet, 5 = Moderately Wet, 6 = Very Wet, 7 = Extremely Wet
        is_wet = wetness >= 4
        alerts: List[Dict[str, str]] = []
        checklist: List[Dict[str, Any]] = []

        # 1. Alertas climáticas
        if is_wet:
            alerts.append({
                "severity": "rain",
                "title": f"Lluvia activa en pista ({cond.get('track_wetness_label', 'Mojado')})",
                "detail": (
                    "Subimos presiones para evacuar agua, ablandamos barras estabilizadoras para ganar tracción "
                    "y suavizamos la entrega. Evita pianos pintados."
                ),
            })
        elif track_temp >= 38.0:
            alerts.append({
                "severity": "hot",
                "title": f"Asfalto muy caliente ({track_temp:.1f} °C)",
                "detail": (
                    f"Un setup normal hecho a 24 °C se pasará de presión (+{track_temp - 25.0:.0f} °C extra en pista). "
                    "Bajamos presiones iniciales y aseguramos el eje trasero."
                ),
            })
        elif track_temp <= 19.0:
            alerts.append({
                "severity": "cold",
                "title": f"Asfalto frío ({track_temp:.1f} °C)",
                "detail": "Mucho agarre una vez caliente, pero cuidado en las vueltas 1 y 2. Subimos presiones de salida.",
            })

        if wind_kmh >= 20.0:
            alerts.append({
                "severity": "wind",
                "title": f"Viento fuerte ({wind_kmh:.0f} km/h)",
                "detail": "Con viento de cola en recta tendrás menos freno aerodinámico: frena 10-15 m antes.",
            })

        if is_fixed:
            alerts.append({
                "severity": "fixed",
                "title": "Serie con Setup Fijo (Fixed Setup)",
                "detail": "El garaje mecánico está bloqueado por iRacing; aquí tienes tus ajustes permitidos en cabina (Blackbox / Volante).",
            })

        recommended_base_sto = car.baseline_sto_wet if is_wet else car.baseline_sto_dry.get(track.downforce_level, "baseline.sto")

        # 2. Compuesto de neumáticos (soporta iRacing en Español "Seco"/"Mojado" e Inglés "Dry"/"Wet")
        comp_path, comp_curr = find_garage_key(raw_setup, ("TireCompound", "TireType"))
        if not is_fixed and car.has_wet_tire_compound and (comp_path is not None or not is_live_iracing):
            curr_str = str(comp_curr or "Dry")
            curr_low = curr_str.lower()
            is_spanish_garage = any(w in curr_low for w in ("seco", "mojado", "lluvia", "blando", "duro"))
            if is_wet:
                target_comp = "Mojado" if is_spanish_garage else "Wet"
                matched = any(w in curr_low for w in ("wet", "mojado", "lluvia", "rain"))
            else:
                target_comp = "Seco" if is_spanish_garage else "Dry"
                matched = any(w in curr_low for w in ("dry", "seco", "slick", "hard", "medium", "soft"))
            checklist.append({
                "id": "tire_compound",
                "category": "Neumáticos",
                "garage_location_es": format_location_es(comp_path, "NEUMÁTICOS › Tipo de neumático"),
                "parameter_es": "Tipo de neumático",
                "current_value": curr_str,
                "recommended_value": target_comp,
                "action_es": "Listo" if matched else f"Cambiar a {target_comp}",
                "mock_apply_value": target_comp,
                "setup_path": comp_path or ["TiresAero", "TireType", "TireCompound"],
                "status": "matched" if matched else "adjust",
                "priority": "critical" if not matched else "ok",
                "reason_es": "Pista mojada requiere neumático de lluvia." if is_wet else "Pista seca requiere neumático liso (Seco / Dry).",
            })

        # 3. Presiones de las 4 llantas (respeta psi / bar / kPa del usuario automáticamente)
        if not is_fixed:
            if is_wet:
                base_cold_kpa = car.wet_cold_kpa + max(0, wetness - 4) * 2.0
            else:
                temp_delta = track_temp - 26.0
                base_cold_kpa = car.optimal_cold_26c_kpa - (temp_delta * 0.52)
                if comfort.session_goal == "qualy":
                    base_cold_kpa += 2.2
                elif comfort.session_goal == "endurance":
                    base_cold_kpa -= 1.5
                if "tires_overheating" in symptoms:
                    base_cold_kpa -= 2.0

            corner_specs = [
                ("LeftFront", "Presión inicial — Parte Delantera Izquierda", True, "left"),
                ("RightFront", "Presión inicial — Delantero Derecho", True, "right"),
                ("LeftRear", "Presión inicial — Parte Trasera Izquierda", False, "left"),
                ("RightRear", "Presión inicial — Trasero Derecho", False, "right"),
            ]
            tires_tel = telemetry.get("tires") or {}

            for corner_key, label_es, is_front, side in corner_specs:
                cpath, cdict = find_corner_dict_in_setup(raw_setup, corner_key)
                if is_live_iracing and not cdict and not tires_tel.get(corner_key, {}).get("cold_kpa"):
                    continue

                p_kpa = base_cold_kpa + (car.front_bias_offset_kpa if is_front else 0.0)
                if not is_wet:
                    if track.loaded_side == "left_heavy" and side == "left":
                        p_kpa -= 1.5
                    elif track.loaded_side == "right_heavy" and side == "right":
                        p_kpa -= 1.5
                    if comfort.balance_style == "safe" and not is_front:
                        p_kpa -= 1.0
                    elif is_esports:
                        # Filosofía Esports: buscar límite mínimo legal delante para máxima mordida y +0.8 kPa atrás para rotación
                        p_kpa += -1.8 if is_front else -1.0

                # Ajustar exactamente al escalón real de 0.5 psi (3-4 kPa) del garaje de iRacing
                p_kpa = snap_kpa_to_iracing_step(p_kpa, car.min_cold_kpa)

                c_tel = tires_tel.get(corner_key) or {}
                curr_raw = cdict.get("StartingPressure") or cdict.get("ColdPressure") or c_tel.get("raw_starting") or f"{int(round(snap_kpa_to_iracing_step(car.optimal_cold_26c_kpa, car.min_cold_kpa)))} kPa"
                unit = detect_pressure_unit(curr_raw)
                curr_kpa = pressure_to_kpa(curr_raw)
                if curr_kpa <= 0 and float(c_tel.get("cold_kpa") or 0) > 0:
                    curr_kpa = float(c_tel["cold_kpa"])

                # Comparar por escalones reales de 0.5 psi (tolerancia ±2.1 kPa < 3.45 kPa de 1 clic)
                matched = abs(curr_kpa - p_kpa) <= 2.1
                target_formatted = format_pressure_in_unit(p_kpa, unit)
                action = "Listo" if matched else build_pressure_clicks_action(curr_kpa, p_kpa, unit)

                setup_key_name = "ColdPressure" if "ColdPressure" in cdict and "StartingPressure" not in cdict else "StartingPressure"
                full_setup_path = (cpath + [setup_key_name]) if cpath else ["TiresAero", f"{corner_key}Tire", "StartingPressure"]

                checklist.append({
                    "id": f"pressure_{corner_key.lower()}",
                    "category": "Neumáticos",
                    "garage_location_es": format_location_es(full_setup_path, f"Tires › {corner_key}"),
                    "parameter_es": label_es,
                    "current_value": str(curr_raw) if str(curr_raw).strip() else format_pressure_in_unit(curr_kpa, unit),
                    "recommended_value": target_formatted,
                    "action_es": action,
                    "mock_apply_value": target_formatted,
                    "setup_path": full_setup_path,
                    "status": "matched" if matched else "adjust",
                    "priority": "high" if abs(curr_kpa - p_kpa) > 3.8 else ("medium" if not matched else "ok"),
                    "reason_es": (
                        f"Para asfalto a {track_temp:.1f} °C buscando llegar a {car.target_hot_kpa_min:.0f}-{car.target_hot_kpa_max:.0f} kPa "
                        f"({kpa_to_psi(car.target_hot_kpa_min)}-{kpa_to_psi(car.target_hot_kpa_max)} psi) en caliente."
                    ),
                })

        # 4. Reparto de Frenada (Brake Bias) — fusionado con dcBrakeBias en vivo (60 Hz)
        bb_path, bb_curr = find_garage_key(raw_setup, ("BrakePressureBias", "BrakeBias"), substring_match=True)
        live_bb = live_controls.get("dc_brake_bias")
        if bb_path is not None or live_bb is not None or not is_live_iracing:
            base_bb_raw = get_value_at_path(base_setup, bb_path) if bb_path else None
            anchor_bb = parse_float_from_unit(base_bb_raw, car.base_brake_bias)

            bb_delta = 0.0
            if comfort.balance_style == "safe":
                bb_delta += 0.6
            elif is_esports:
                bb_delta -= 1.0
            if comfort.brake_stability == "high_stability":
                bb_delta += 0.4
            elif comfort.brake_stability == "trail_rotation":
                bb_delta -= 0.4
            if is_wet:
                bb_delta += -0.4 if car.has_abs else 0.8
            if "entry_oversteer" in symptoms:
                bb_delta += 0.8
            if "entry_understeer" in symptoms:
                bb_delta -= 0.5
            if "brake_lockup" in symptoms:
                bb_delta += 0.4 if car.has_abs else -0.4

            target_bb = round(anchor_bb + bb_delta, 1)
            if isinstance(live_bb, (int, float)) and 30.0 <= float(live_bb) <= 85.0:
                curr_bb_val = round(float(live_bb), 1)
                curr_bb_str = f"{curr_bb_val:.1f}%"
            else:
                curr_bb_val = parse_float_from_unit(bb_curr, anchor_bb)
                curr_bb_str = str(bb_curr or f"{curr_bb_val:.1f}%")

            bb_matched = abs(curr_bb_val - target_bb) <= 0.35
            checklist.append({
                "id": "brake_bias",
                "category": "Frenos y Cabina",
                "garage_location_es": format_location_es(bb_path, "FRENOS/UNIDAD MOTRIZ › Especificaciones de los frenos"),
                "parameter_es": "Reparto de la presión de frenada (Brake Bias)",
                "current_value": curr_bb_str,
                "recommended_value": f"{target_bb:.1f}%",
                "action_es": "Listo" if bb_matched else build_numeric_action_label(curr_bb_val, target_bb, "%", 1),
                "mock_apply_value": f"{target_bb:.1f}%",
                "setup_path": bb_path or ["Chassis", "Front", "BrakePressureBias"],
                "status": "matched" if bb_matched else "adjust",
                "priority": "high" if abs(curr_bb_val - target_bb) >= 0.8 else ("medium" if not bb_matched else "ok"),
                "reason_es": "También puedes moverlo directo desde la Blackbox o perilla del volante sin abrir el garaje.",
            })

        # 5. Control de Tracción y ABS (soporta sufijos "4 (TC-CON)", "1 (TC)", "6 (TCLA)", "3 (ABS)")
        tc_path, tc_curr = find_garage_key(
            raw_setup,
            ("TractionControlSetting1", "TcSetting", "Tc1Setting", "TractionControl", "TractionControlGain"),
        )
        live_tc = live_controls.get("dc_tc")
        if car.has_tc and (tc_path is not None or live_tc is not None or not is_live_iracing):
            raw_tc_str = str(tc_curr or "4")
            tc_suffix_match = re.search(r"(\s*\([^)]+\))", raw_tc_str)
            tc_suffix = tc_suffix_match.group(1) if tc_suffix_match else ""
            base_tc = int(round(parse_float_from_unit(get_value_at_path(base_setup, tc_path), 4)))
            tc_delta = 0
            if comfort.balance_style == "safe":
                tc_delta += 1
            elif is_esports:
                tc_delta -= 2
            if is_wet:
                tc_delta += 2
            elif track_temp >= 38.0:
                tc_delta += 1
            if "exit_oversteer" in symptoms or "tires_overheating" in symptoms:
                tc_delta += 1
            target_tc = max(1, min(10, base_tc + tc_delta))
            curr_tc = int(round(float(live_tc))) if isinstance(live_tc, (int, float)) and live_tc > 0 else int(round(parse_float_from_unit(tc_curr, base_tc)))
            tc_matched = curr_tc == target_tc
            checklist.append({
                "id": "traction_control",
                "category": "Frenos y Cabina",
                "garage_location_es": format_location_es(tc_path, "FRENOS/UNIDAD MOTRIZ › Control de tracción"),
                "parameter_es": "Control de tracción (TC)",
                "current_value": f"{curr_tc}{tc_suffix}",
                "recommended_value": f"{target_tc}{tc_suffix}",
                "action_es": "Listo" if tc_matched else build_numeric_action_label(curr_tc, target_tc, " clic", 0),
                "mock_apply_value": f"{target_tc}{tc_suffix}",
                "setup_path": tc_path or ["BrakesDriveUnit", "InCarDials", "TcSetting"],
                "status": "matched" if tc_matched else "adjust",
                "priority": "medium" if not tc_matched else "ok",
                "reason_es": "Cuida la tracción trasera al acelerar según temperatura de pista y modo seleccionado.",
            })

        abs_path, abs_curr = find_garage_key(raw_setup, ("AbsSetting", "ABS"))
        live_abs = live_controls.get("dc_abs")
        if car.has_abs and (abs_path is not None or live_abs is not None or (not is_live_iracing and not is_fixed)):
            raw_abs_str = str(abs_curr or "4")
            abs_suffix_match = re.search(r"(\s*\([^)]+\))", raw_abs_str)
            abs_suffix = abs_suffix_match.group(1) if abs_suffix_match else ""
            base_abs = int(round(parse_float_from_unit(get_value_at_path(base_setup, abs_path), 4)))
            abs_delta = (
                (1 if comfort.brake_stability == "high_stability" else (-1 if is_esports else 0))
                + (2 if is_wet else 0)
                + (1 if "brake_lockup" in symptoms else 0)
            )
            target_abs = max(1, min(10, base_abs + abs_delta))
            curr_abs = int(round(float(live_abs))) if isinstance(live_abs, (int, float)) and live_abs > 0 else int(round(parse_float_from_unit(abs_curr, base_abs)))
            abs_matched = curr_abs == target_abs
            checklist.append({
                "id": "abs_setting",
                "category": "Frenos y Cabina",
                "garage_location_es": format_location_es(abs_path, "FRENOS/UNIDAD MOTRIZ › En cabina"),
                "parameter_es": "Asistencia ABS",
                "current_value": f"{curr_abs}{abs_suffix}",
                "recommended_value": f"{target_abs}{abs_suffix}",
                "action_es": "Listo" if abs_matched else build_numeric_action_label(curr_abs, target_abs, " clic", 0),
                "mock_apply_value": f"{target_abs}{abs_suffix}",
                "setup_path": abs_path or ["BrakesDriveUnit", "InCarDials", "AbsSetting"],
                "status": "matched" if abs_matched else "adjust",
                "priority": "medium" if not abs_matched else "ok",
                "reason_es": "Evita bloqueos en baches o asfalto húmedo.",
            })

        # 6. Suspensión, Diferencial y Aero (prioriza ArbSetting "6-5" sobre ArbBlades "Fina", y soporta español/inglés)
        if not is_fixed:
            arb_keys = ("ArbSetting", "ARB_Setting", "SwayBar", "ArbStiffness", "ArbBlades", "AntiRollBar")
            farb_path, farb_curr = find_garage_key(raw_setup, arb_keys, "Front")
            rarb_path, rarb_curr = find_garage_key(raw_setup, arb_keys, "Rear")

            farb_delta = 0
            rarb_delta = 0
            if comfort.balance_style == "safe":
                if not is_wet:
                    farb_delta += 1
                rarb_delta -= 1
            elif is_esports:
                farb_delta -= 1
                if not is_wet:
                    rarb_delta += 2
            if comfort.kerb_absorption == "soft" or "kerb_bounce" in symptoms:
                farb_delta -= 1
                rarb_delta -= 1
            if is_wet:
                farb_delta -= 2
                rarb_delta -= 2
            if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                farb_delta -= 1
            if "entry_oversteer" in symptoms:
                farb_delta += 1
                rarb_delta -= 1
            if "exit_oversteer" in symptoms:
                rarb_delta -= 1

            for arb_id, label_es, apath, acurr, adelta, reason_txt in (
                (
                    "front_arb",
                    "Ajuste de la barra estabilizadora (Parte Delantera)",
                    farb_path,
                    farb_curr,
                    farb_delta,
                    "Más blanda ayuda a meter la trompa en curva y absorber pianos.",
                ),
                (
                    "rear_arb",
                    "Ajuste de la barra estabilizadora (Trasera)",
                    rarb_path,
                    rarb_curr,
                    rarb_delta,
                    "Más blanda planta el eje trasero al acelerar y evita trompos.",
                ),
            ):
                if apath is None and is_live_iracing:
                    continue
                base_raw = str(get_value_at_path(base_setup, apath) or acurr or "3").strip()
                curr_str = str(acurr if acurr is not None else "3").strip()

                pair_match = re.match(r"^(\d+)\s*-\s*(\d+)$", base_raw)
                matched_en = next((w for w in WORD_STIFFNESS_SCALE_EN if w.lower() in base_raw.lower()), None)
                matched_es = next((w for w in WORD_STIFFNESS_SCALE_ES if w.lower() in base_raw.lower()), None)

                if pair_match:
                    norm_base_pair = f"{pair_match.group(1)}-{pair_match.group(2)}"
                    norm_curr_pair = re.sub(r"\s+", "", curr_str)
                    base_idx = ARB_PAIR_SCALE.index(norm_base_pair) if norm_base_pair in ARB_PAIR_SCALE else 4
                    targ_idx = max(0, min(len(ARB_PAIR_SCALE) - 1, base_idx + max(-3, min(3, adelta))))
                    target_str = ARB_PAIR_SCALE[targ_idx]
                    is_ok = norm_curr_pair == target_str
                    action_txt = "Listo" if is_ok else f"Ajustar a {target_str}"
                elif matched_en or matched_es:
                    scale = WORD_STIFFNESS_SCALE_EN if matched_en else WORD_STIFFNESS_SCALE_ES
                    word = matched_en or matched_es
                    assert word is not None
                    base_idx = scale.index(word)
                    targ_idx = max(0, min(len(scale) - 1, base_idx + max(-2, min(2, adelta))))
                    target_str = scale[targ_idx]
                    is_ok = target_str.lower() in curr_str.lower()
                    action_txt = "Listo" if is_ok else f"Cambiar a {target_str}"
                else:
                    base_num = int(round(parse_float_from_unit(base_raw, 3)))
                    curr_num = int(round(parse_float_from_unit(curr_str, base_num)))
                    targ_num = max(1, min(8, base_num + max(-2, min(2, adelta))))
                    target_str = str(targ_num)
                    is_ok = curr_num == targ_num
                    action_txt = "Listo" if is_ok else build_numeric_action_label(curr_num, targ_num, " punto", 0)

                checklist.append({
                    "id": arb_id,
                    "category": "Suspensión y Chasis",
                    "garage_location_es": format_location_es(apath, "Chassis / Suspension"),
                    "parameter_es": label_es,
                    "current_value": curr_str,
                    "recommended_value": target_str,
                    "action_es": action_txt,
                    "mock_apply_value": target_str,
                    "setup_path": apath or ["Chassis", "Front" if arb_id == "front_arb" else "Rear", "ArbBlades"],
                    "status": "matched" if is_ok else "adjust",
                    "priority": "medium" if not is_ok else "ok",
                    "reason_es": reason_txt,
                })

            # Diferencial (relativo al base_setup y respetando Nm o lb-ft)
            diff_path, diff_curr = find_garage_key(raw_setup, ("DiffPreload", "Preload"))
            if diff_path is not None or (not is_live_iracing and car.category in ("GT3", "GT4")):
                base_diff_raw = str(get_value_at_path(base_setup, diff_path) or diff_curr or "65 Nm")
                curr_diff_raw = str(diff_curr or base_diff_raw)
                is_lbft = "lb" in curr_diff_raw.lower() or "ft" in curr_diff_raw.lower()
                unit_lbl = " ft-lb" if is_lbft else " Nm"
                step_size = 4.0 if is_lbft else 5.0

                base_d = parse_float_from_unit(base_diff_raw, 65.0)
                curr_d = parse_float_from_unit(curr_diff_raw, base_d)
                d_steps = 0
                if comfort.balance_style == "safe":
                    d_steps += 2
                elif is_esports:
                    d_steps -= 3
                if is_wet:
                    d_steps -= 3
                if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                    d_steps -= 2
                if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                    d_steps += 2

                target_d = max(0.0, round((base_d + d_steps * step_size) / step_size) * step_size)
                diff_ok = abs(curr_d - target_d) <= step_size * 1.05
                target_d_str = f"{int(round(target_d))}{unit_lbl}"
                checklist.append({
                    "id": "diff_preload",
                    "category": "Suspensión y Chasis",
                    "garage_location_es": format_location_es(diff_path, "FRENOS/UNIDAD MOTRIZ › Especificaciones del diferencial trasero"),
                    "parameter_es": "Precarga del diferencial trasero",
                    "current_value": curr_diff_raw,
                    "recommended_value": target_d_str,
                    "action_es": "Listo" if diff_ok else build_numeric_action_label(curr_d, target_d, unit_lbl, 0),
                    "mock_apply_value": target_d_str,
                    "setup_path": diff_path or ["Chassis", "Rear", "DiffPreload"],
                    "status": "matched" if diff_ok else "adjust",
                    "priority": "medium" if not diff_ok else "ok",
                    "reason_es": "Más precarga estabiliza al soltar gas; menos precarga ayuda a doblar cerrado y en lluvia.",
                })

            # Altura trasera / Desviación del asiento del muelle (si existe SpringPerchOffset, es el campo editable real del garaje)
            perch_path, perch_curr = find_garage_key(raw_setup, ("SpringPerchOffset",), "Rear")
            rrh_path, rrh_curr = find_garage_key(raw_setup, ("RideHeight", "RearRideHeight"), "Rear")
            # En carros modernos (ej. 992 Cup / GTP) RideHeight es solo lectura cuando existe SpringPerchOffset o PushrodLengthOffset
            has_perch_only = perch_path is not None
            if (rrh_path is not None and not has_perch_only) or has_perch_only:
                use_path = perch_path if has_perch_only else rrh_path
                use_curr = perch_curr if has_perch_only else rrh_curr
                base_rrh_raw = str(get_value_at_path(base_setup, use_path) or use_curr)
                curr_rrh_raw = str(use_curr)
                is_inches = "in" in curr_rrh_raw.lower()

                delta_mm = 0.0
                if comfort.balance_style == "safe":
                    delta_mm -= 2.0
                elif is_esports:
                    delta_mm += 3.5
                if track.bumpiness == "bumpy" or "kerb_bounce" in symptoms:
                    delta_mm += 2.0
                if is_wet:
                    delta_mm += 3.0
                if "slow_straights" in symptoms and car.has_aero:
                    delta_mm -= 1.5

                # En SpringPerchOffset de Porsche/GT, menor offset (o más negativo) suele subir la altura o viceversa según geometría; mantenemos delta suave de ±1.0 mm
                if has_perch_only:
                    delta_mm = max(-1.5, min(1.5, delta_mm * 0.4))

                base_val = parse_float_from_unit(base_rrh_raw, 68.0)
                curr_val = parse_float_from_unit(curr_rrh_raw, base_val)

                if is_inches:
                    target_val = round(base_val + (delta_mm / 25.4), 2)
                    rrh_ok = abs(curr_val - target_val) <= 0.05
                    target_rrh_str = f"{target_val:.2f} in"
                    action_rrh = "Listo" if rrh_ok else build_numeric_action_label(curr_val, target_val, " in", 2)
                else:
                    target_val = round(base_val + delta_mm, 1)
                    rrh_ok = abs(curr_val - target_val) <= (0.45 if has_perch_only else 1.2)
                    target_rrh_str = f"{target_val:.2f} mm" if has_perch_only else f"{target_val:.1f} mm"
                    action_rrh = "Listo" if rrh_ok else build_numeric_action_label(curr_val, target_val, " mm", 2 if has_perch_only else 1)

                checklist.append({
                    "id": "rear_ride_height",
                    "category": "Aerodinámica y Alturas",
                    "garage_location_es": format_location_es(use_path, "CHASIS › Parte Trasera Izquierda / Trasero Derecho"),
                    "parameter_es": "Desviación del asiento del muelle (Trasero)" if has_perch_only else "Altura de marcha trasera (Rake)",
                    "current_value": curr_rrh_raw,
                    "recommended_value": target_rrh_str,
                    "action_es": action_rrh,
                    "mock_apply_value": target_rrh_str,
                    "setup_path": use_path,
                    "status": "matched" if rrh_ok else "adjust",
                    "priority": "medium" if not rrh_ok else "ok",
                    "reason_es": "Ajusta la inclinación trasera (rake) sobre la base real de tu carro.",
                })

            # Alerón trasero (soporta formato "3.0°" en español, "4 deg" en inglés o entero)
            if car.has_aero:
                wing_path, wing_curr = find_garage_key(
                    raw_setup,
                    ("RearWingSetting", "WingSetting", "WingAngle", "RearWing", "Wing_Angle"),
                    "Rear",
                    substring_match=True,
                )
                if wing_path is None:
                    wing_path, wing_curr = find_garage_key(
                        raw_setup,
                        ("RearWingSetting", "WingSetting", "WingAngle", "RearWing", "Wing_Angle"),
                        substring_match=True,
                    )
                if wing_path is not None or not is_live_iracing:
                    base_w_raw = str(get_value_at_path(base_setup, wing_path) or wing_curr or "4 deg")
                    curr_w_raw = str(wing_curr or base_w_raw)
                    has_deg_symbol = "°" in curr_w_raw
                    has_decimal = "." in curr_w_raw
                    has_deg_word = "deg" in curr_w_raw.lower()

                    base_w = parse_float_from_unit(base_w_raw, 4.0)
                    curr_w = parse_float_from_unit(curr_w_raw, base_w)

                    if is_live_iracing:
                        w_delta = 0.0
                    else:
                        df_map = {"ultra_low": -3.0, "low": -1.0, "medium": 1.0, "high": 3.0}
                        w_delta = df_map.get(track.downforce_level, 0.0)

                    if comfort.balance_style == "safe":
                        w_delta += 1.0
                    elif is_esports and track.downforce_level != "ultra_low":
                        w_delta -= 2.0 if track.downforce_level in ("medium", "high") else 1.0
                    elif is_esports and track.downforce_level == "ultra_low":
                        w_delta -= 1.0
                    if track.altitude_m >= 600:
                        w_delta += 1.0
                    if is_wet:
                        w_delta += 3.0
                    if "slow_straights" in symptoms:
                        w_delta -= 1.0
                    if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                        w_delta += 1.0

                    target_w = round(base_w + w_delta, 1) if is_live_iracing else max(0.0, min(12.0, round(base_w + w_delta, 1)))
                    wing_ok = abs(curr_w - target_w) <= 0.35

                    if has_deg_symbol:
                        target_w_str = f"{target_w:.1f}°" if has_decimal else f"{int(round(target_w))}°"
                        w_unit_lbl = "°"
                    elif has_deg_word:
                        target_w_str = f"{target_w:.1f} deg" if has_decimal else f"{int(round(target_w))} deg"
                        w_unit_lbl = " deg"
                    else:
                        target_w_str = f"{int(round(target_w))}"
                        w_unit_lbl = " clic"

                    checklist.append({
                        "id": "rear_wing",
                        "category": "Aerodinámica y Alturas",
                        "garage_location_es": format_location_es(wing_path, "CHASIS › Trasera"),
                        "parameter_es": "Ángulo del alerón trasero",
                        "current_value": curr_w_raw,
                        "recommended_value": target_w_str,
                        "action_es": "Listo" if wing_ok else build_numeric_action_label(curr_w, target_w, w_unit_lbl, 1 if has_decimal else 0),
                        "mock_apply_value": target_w_str,
                        "setup_path": wing_path or ["TiresAero", "AeroSettings", "RearWingSetting"],
                        "status": "matched" if wing_ok else "adjust",
                        "priority": "high" if abs(curr_w - target_w) >= 2.0 else ("medium" if not wing_ok else "ok"),
                        "reason_es": f"Ajustado para pista '{track.downforce_level}', lluvia/viento y modo seleccionado.",
                    })

        # 7. Combustible Inteligente (soporta Litros 'L' y Galones 'gal' automáticamente)
        lap_time_s = estimate_lap_time_seconds(car, track, wetness)
        measured_fpl = float(telemetry.get("measured_fuel_per_lap_liters") or 0.0)
        est_fpl = measured_fpl if measured_fpl > 0.15 else round(car.fuel_per_km_liters * track.length_km * (0.92 if is_wet else 1.0), 2)

        if comfort.session_goal == "qualy":
            race_laps = 3
            q_margin = 0.6 if is_esports else 1.2
            target_fuel_l = round((race_laps + q_margin) * est_fpl, 1)
        else:
            race_laps = max(1, math.ceil((comfort.race_minutes * 60.0) / max(30.0, lap_time_s)))
            safety_margin = 0.5 if is_esports else 1.4
            extra_laps = safety_margin + (0.5 if comfort.formation_lap else 0.0)
            target_fuel_l = round((race_laps + extra_laps) * est_fpl, 1)

        needs_pit_stop = target_fuel_l > car.tank_capacity_liters
        rec_start_l = min(car.tank_capacity_liters, target_fuel_l)

        fuel_path, fuel_curr = find_garage_key(raw_setup, ("FuelLevel", "Fuel"))
        if not is_fixed and (fuel_path is not None or not is_live_iracing):
            curr_fuel_raw = str(fuel_curr or f"{float(telemetry.get('fuel_level_liters') or 30.0):.1f} L")
            is_gal = "gal" in curr_fuel_raw.lower()
            curr_fuel_l = volume_to_liters(curr_fuel_raw)
            fuel_matched = abs(curr_fuel_l - rec_start_l) <= max(2.0, est_fpl * 0.65)

            if is_gal:
                curr_disp = round(curr_fuel_l / 3.78541, 1)
                targ_disp = round(rec_start_l / 3.78541, 1)
                rec_fuel_str = f"{targ_disp:.1f} gal"
                fuel_action = "Listo" if fuel_matched else build_numeric_action_label(curr_disp, targ_disp, " gal", 1)
            else:
                rec_fuel_str = f"{rec_start_l:.1f} L"
                fuel_action = "Listo" if fuel_matched else build_numeric_action_label(curr_fuel_l, rec_start_l, " L", 1)

            checklist.append({
                "id": "fuel_level",
                "category": "Combustible",
                "garage_location_es": format_location_es(fuel_path, "FRENOS/UNIDAD MOTRIZ › Combustible"),
                "parameter_es": "Nivel de combustible",
                "current_value": curr_fuel_raw,
                "recommended_value": rec_fuel_str,
                "action_es": fuel_action,
                "mock_apply_value": rec_fuel_str,
                "setup_path": fuel_path or ["Chassis", "Rear", "FuelLevel"],
                "status": "matched" if fuel_matched else "adjust",
                "priority": "critical" if curr_fuel_l < (rec_start_l - est_fpl) and not needs_pit_stop else ("medium" if not fuel_matched else "ok"),
                "reason_es": (
                    f"{'Clasificación ligera' if comfort.session_goal == 'qualy' else f'{race_laps} vueltas est. ({comfort.race_minutes} min) + margen'} "
                    f"({'consumo real IBT' if measured_fpl > 0.15 else 'consumo est.'} {est_fpl:.2f} L/vta)."
                ),
            })

        # 8. Puntaje de Comodidad
        total_items = len(checklist)
        matched_items = sum(1 for item in checklist if item["status"] == "matched")
        penalty = sum(
            22 if i["priority"] == "critical" else (11 if i["priority"] == "high" else 6)
            for i in checklist
            if i["status"] != "matched"
        )
        comfort_score = max(18, min(100, 100 - penalty)) if total_items > 0 else 100
        if matched_items == total_items and total_items > 0:
            comfort_score = 100

        return {
            "recommended_base_sto": recommended_base_sto,
            "comfort_score": comfort_score,
            "matched_count": matched_items,
            "total_count": total_items,
            "alerts": alerts,
            "fuel_plan": {
                "estimated_lap_time_s": lap_time_s,
                "fuel_per_lap_liters": est_fpl,
                "estimated_laps": race_laps,
                "total_fuel_needed_liters": target_fuel_l,
                "recommended_start_liters": rec_start_l,
                "tank_capacity_liters": car.tank_capacity_liters,
                "needs_pit_stop": needs_pit_stop,
            },
            "tire_targets": {
                "min_cold_kpa": car.min_cold_kpa,
                "target_hot_min_kpa": car.target_hot_kpa_min,
                "target_hot_max_kpa": car.target_hot_kpa_max,
                "target_hot_min_psi": kpa_to_psi(car.target_hot_kpa_min),
                "target_hot_max_psi": kpa_to_psi(car.target_hot_kpa_max),
            },
            "checklist": checklist,
            "driver_tips_es": self._build_driving_tips(car, track, track_temp, is_wet, comfort),
        }

    @staticmethod
    def _build_driving_tips(
        car: CarProfile,
        track: TrackProfile,
        track_temp: float,
        is_wet: bool,
        comfort: DriverComfortProfile,
    ) -> List[str]:
        tips = list(car.quirks_es[:2])
        if track.notes_es:
            tips.append(f"Pista: {track.notes_es}")
        if is_wet:
            tips.append("En lluvia frena fuera de la línea negra engomada y evita tocar pianos pintados al acelerar.")
        elif track_temp >= 38.0:
            tips.append("Con asfalto caliente no gires el volante de más: arrastrar el frente dispara la temperatura superficial.")
        if comfort.balance_style == "safe":
            tips.append("Modo SEGURO activo: cola plantada, frenada estable y margen extra de combustible para cero sustos.")
        elif comfort.balance_style in ("esports", "agile"):
            tips.append(
                "Modo ESPORTS activo: rake alto, menos alerón/TC, diferencial libre y freno atrás. "
                "Entra haciendo trail-braking fino porque la cola rotará muy rápido hacia el vértice."
            )
        return tips
