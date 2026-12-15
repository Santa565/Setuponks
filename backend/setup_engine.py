"""
Motor de Ingeniería Física y Comodidad del Piloto para Setuponks.
Cruza en tiempo real:
  (1) Carro + Estructura real `CarSetup` del garaje
  (2) Pista (carga aero, pianos, baches, altitud, lado más cargado)
  (3) Condiciones actuales (TrackTemp, AirTemp, Viento, Humedad, Lluvia Tempest)
  (4) Perfil de Comodidad del Usuario + Síntomas en Pista ("¿Qué sientes?")
para generar una receta exacta y comparar cada valor contra lo que está puesto en el garaje de iRacing.
"""

from __future__ import annotations
import math
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple

from iracing_connector import parse_float_from_unit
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
) -> Tuple[Optional[List[str]], Optional[Any]]:
    """
    Busca recursivamente en el árbol `CarSetup` YAML de iRacing una clave compatible
    (opcionalmente priorizando una sub-sección como 'Front' o 'Rear').
    Devuelve (ruta_de_claves, valor_actual).
    """
    matches: List[Tuple[List[str], Any]] = []
    lower_candidates = {k.lower() for k in candidate_keys}

    def _walk(node: Any, path: List[str]) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                next_path = path + [str(k)]
                if isinstance(v, dict):
                    _walk(v, next_path)
                else:
                    if str(k).lower() in lower_candidates:
                        matches.append((next_path, v))

    _walk(tree, [])
    if not matches:
        return None, None
    if section_hint:
        hint_low = section_hint.lower()
        for p, v in matches:
            if any(hint_low in seg.lower() for seg in p[:-1]):
                return p, v
    return matches[0]


def format_same_unit_pressure(target_kpa: float, current_raw: Any) -> str:
    """Formatea la presión recomendada respetando si el usuario usa PSI, bar o kPa en iRacing."""
    raw_txt = str(current_raw or "").lower()
    psi_val = kpa_to_psi(target_kpa)
    if "psi" in raw_txt:
        return f"{psi_val:.1f} psi ({int(round(target_kpa))} kPa)"
    if "bar" in raw_txt:
        return f"{target_kpa / 100.0:.2f} bar ({psi_val:.1f} psi)"
    return f"{int(round(target_kpa))} kPa ({psi_val:.1f} psi)"


def format_mock_apply_pressure(target_kpa: float, current_raw: Any) -> str:
    raw_txt = str(current_raw or "").lower()
    if "psi" in raw_txt:
        return f"{kpa_to_psi(target_kpa):.1f} psi"
    if "bar" in raw_txt:
        return f"{target_kpa / 100.0:.2f} bar"
    return f"{int(round(target_kpa))} kPa"


def estimate_lap_time_seconds(car: CarProfile, track: TrackProfile, wetness: int) -> float:
    avg_speeds_kmh = {
        "Rookie/D": 144.0,
        "GT4": 164.0,
        "GT3": 184.0,
        "Formula": 180.0,
        "Prototype": 206.0,
        "Dynamic": 168.0,
    }
    speed = avg_speeds_kmh.get(car.category, 168.0)
    if track.downforce_level == "ultra_low":
        speed *= 1.12
    elif track.downforce_level == "high":
        speed *= 0.93
    if wetness >= 3:
        speed *= max(0.82, 1.0 - 0.03 * wetness)
    return round((track.length_km / max(80.0, speed)) * 3600.0, 1)


class SetupEngineerEngine:
    """Motor central que calcula recomendaciones y las audita en tiempo real contra el garaje actual."""

    def generate_plan(
        self,
        snapshot: Dict[str, Any],
        comfort: DriverComfortProfile,
    ) -> Dict[str, Any]:
        raw_setup: Dict[str, Any] = snapshot.get("raw_car_setup") or {}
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
        air_temp = float(cond.get("air_temp_c", 22.0))
        wind_kmh = float(cond.get("wind_speed_kmh", 0.0))
        wetness = int(cond.get("track_wetness", 0))
        symptoms = set(comfort.active_symptoms or [])

        is_wet = wetness >= 3
        alerts: List[Dict[str, str]] = []
        checklist: List[Dict[str, Any]] = []

        # 1. Alertas climáticas y de pista
        if is_wet:
            alerts.append({
                "severity": "rain",
                "title": f"Condición de lluvia detectada ({cond.get('track_wetness_label', 'Mojado')})",
                "detail": (
                    "Se prioriza evacuación de agua (presiones altas), suspensión blanda para tracción mecánica "
                    "y entrega suave sin bloqueos. Evita pianos pintados y la línea engomada en frenada."
                ),
            })
        elif track_temp >= 38.0:
            alerts.append({
                "severity": "hot",
                "title": f"Asfalto muy caliente ({track_temp:.1f} °C)",
                "detail": (
                    f"Un setup estándar hecho a 22-25 °C sobrecalentará las gomas (+{track_temp - 25.0:.0f} °C extra). "
                    "Bajamos presiones de salida y protegemos el eje trasero para que no patine a mitad de carrera."
                ),
            })
        elif track_temp <= 19.0:
            alerts.append({
                "severity": "cold",
                "title": f"Pista fría ({track_temp:.1f} °C)",
                "detail": (
                    "Mucho agarre aerodinámico y motor potente, pero las primeras 2 vueltas las gomas estarán heladas. "
                    "Subimos presiones iniciales para generar temperatura rápido."
                ),
            })

        if wind_kmh >= 20.0:
            alerts.append({
                "severity": "wind",
                "title": f"Viento fuerte ({wind_kmh:.0f} km/h)",
                "detail": (
                    "Con viento a favor en una recta deberás frenar 10-15 metros antes porque tendrás menos freno aerodinámico."
                ),
            })

        if track.altitude_m >= 600 and car.has_aero:
            alerts.append({
                "severity": "altitude",
                "title": f"Circuito en altitud ({track.altitude_m} m)",
                "detail": "Menor densidad de aire: añadimos compensación de carga aerodinámica para mantener el agarre en curva rápida.",
            })

        if is_fixed:
            alerts.append({
                "severity": "fixed",
                "title": "Serie Fixed Setup (Setup Fijo)",
                "detail": (
                    "iRacing bloquea la suspensión y presiones en esta sesión, pero Setuponks ajustó tus controles permitidos "
                    "(Reparto de Frenada / Electrónica en cabina) y guía de conducción para este clima."
                ),
            })

        # 2. Recomendación de archivo base (.sto) para cargar en el garaje
        if is_wet:
            recommended_base_sto = car.baseline_sto_wet
        else:
            recommended_base_sto = car.baseline_sto_dry.get(track.downforce_level, "baseline.sto")

        # 3. Compuesto de neumáticos (si aplica y no es Fixed)
        if not is_fixed and car.has_wet_tire_compound:
            comp_path, comp_curr = find_garage_key(raw_setup, ("TireCompound", "TireType"))
            target_comp = "Wet" if is_wet else "Dry"
            curr_str = str(comp_curr or "Dry")
            matched = target_comp.lower() in curr_str.lower()
            checklist.append({
                "id": "tire_compound",
                "category": "Neumáticos",
                "parameter_es": "Compuesto de Neumáticos",
                "current_value": curr_str,
                "recommended_value": target_comp,
                "mock_apply_value": target_comp,
                "setup_path": comp_path or ["TiresAero", "TireType", "TireCompound"],
                "status": "matched" if matched else "adjust",
                "priority": "critical" if not matched else "ok",
                "reason_es": (
                    "Pista mojada: el slick seco hará aquaplaning inmediato."
                    if is_wet
                    else "Pista seca o con humedad mínima: el compuesto Dry evita derretir tacos en 3 vueltas."
                ),
            })

        # 4. Cálculo físico de presiones en las 4 esquinas (LF, RF, LR, RR)
        if not is_fixed:
            if is_wet:
                base_cold = car.wet_cold_kpa + max(0, wetness - 3) * 1.8
            else:
                temp_delta = track_temp - 26.0
                base_cold = car.optimal_cold_26c_kpa - (temp_delta * 0.52)
                if comfort.session_goal == "qualy":
                    base_cold += 2.2
                elif comfort.session_goal == "endurance":
                    base_cold -= 1.5
                if "tires_overheating" in symptoms:
                    base_cold -= 2.0

            corner_Specs = [
                ("LeftFront", "Presión Inicial Del. Izquierda (LF)", True, "left"),
                ("RightFront", "Presión Inicial Del. Derecha (RF)", True, "right"),
                ("LeftRear", "Presión Inicial Tras. Izquierda (LR)", False, "left"),
                ("RightRear", "Presión Inicial Tras. Derecha (RR)", False, "right"),
            ]
            tires_tel = telemetry.get("tires") or {}
            hot_mid = (car.target_hot_kpa_min + car.target_hot_kpa_max) / 2.0

            for corner_key, label_es, is_front, side in corner_Specs:
                p_kpa = base_cold
                if is_front:
                    p_kpa += car.front_bias_offset_kpa
                # Compensación asimétrica por sentido y carga lateral del circuito
                if not is_wet:
                    if track.loaded_side == "left_heavy" and side == "left":
                        p_kpa -= 1.5
                    elif track.loaded_side == "right_heavy" and side == "right":
                        p_kpa -= 1.5
                    # Para comodidad "safe", medio kPa menos atrás aumenta huella de tracción
                    if comfort.balance_style == "safe" and not is_front:
                        p_kpa -= 1.0

                # Corrección fina si hay lectura reciente de presión en caliente en telemetría
                c_tel = tires_tel.get(corner_key) or {}
                last_hot = float(c_tel.get("last_hot_kpa") or 0.0)
                tel_note = ""
                if not is_wet and last_hot > 100.0:
                    hot_err = last_hot - hot_mid
                    if abs(hot_err) > 3.5:
                        tel_note = f" (Última en caliente: {last_hot:.0f} kPa vs objetivo {car.target_hot_kpa_min:.0f}-{car.target_hot_kpa_max:.0f} kPa)"

                p_kpa = max(car.min_cold_kpa, round(p_kpa, 0))
                setup_path = ["Tires", corner_key, "StartingPressure"]
                curr_raw = (raw_setup.get("Tires") or {}).get(corner_key, {}).get("StartingPressure", f"{int(car.optimal_cold_26c_kpa)} kPa")
                curr_kpa = float(c_tel.get("cold_kpa") or parse_float_from_unit(curr_raw, car.optimal_cold_26c_kpa))
                matched = abs(curr_kpa - p_kpa) <= 1.6

                side_reason = ""
                if not is_wet and ((track.loaded_side == "left_heavy" and side == "left") or (track.loaded_side == "right_heavy" and side == "right")):
                    side_reason = " Incluye -1.5 kPa por ser el lado más castigado en esta pista."

                checklist.append({
                    "id": f"pressure_{corner_key.lower()}",
                    "category": "Neumáticos",
                    "parameter_es": label_es,
                    "current_value": str(curr_raw),
                    "recommended_value": format_same_unit_pressure(p_kpa, curr_raw),
                    "mock_apply_value": format_mock_apply_pressure(p_kpa, curr_raw),
                    "setup_path": setup_path,
                    "status": "matched" if matched else "adjust",
                    "priority": "high" if abs(curr_kpa - p_kpa) > 3.5 else ("medium" if not matched else "ok"),
                    "reason_es": (
                        f"Calibrado para asfalto a {track_temp:.1f} °C buscando ventana óptima en caliente "
                        f"({car.target_hot_kpa_min:.0f}-{car.target_hot_kpa_max:.0f} kPa).{side_reason}{tel_note}"
                        if not is_wet
                        else "Presión elevada de lluvia para abrir canales de drenaje y evitar aquaplaning."
                    ),
                })

        # 5. Reparto de Frenada (Brake Pressure Bias) — disponible incluso en casi todos los Fixed Setups!
        bb_path, bb_curr = find_garage_key(raw_setup, ("BrakePressureBias", "BrakeBias"))
        target_bb = car.base_brake_bias
        if comfort.balance_style == "safe":
            target_bb += 0.6
        elif comfort.balance_style == "agile":
            target_bb -= 0.5

        if comfort.brake_stability == "high_stability":
            target_bb += 0.4
        elif comfort.brake_stability == "trail_rotation":
            target_bb -= 0.4

        if track.braking_severity == "heavy":
            target_bb += 0.3
        if track_temp >= 38.0:
            target_bb += 0.2

        if is_wet:
            # Distinción física clave: con ABS puedes atrasar un poco para repartir frenada; sin ABS atrasar bloquea atrás y trompea
            target_bb += -0.4 if car.has_abs else 0.9

        if "entry_oversteer" in symptoms:
            target_bb += 0.8
        if "entry_understeer" in symptoms:
            target_bb -= 0.5
        if "brake_lockup" in symptoms:
            target_bb += -0.4 if not car.has_abs else 0.4

        target_bb = round(target_bb, 1)
        curr_bb_val = parse_float_from_unit(bb_curr, car.base_brake_bias)
        bb_matched = abs(curr_bb_val - target_bb) <= 0.35

        checklist.append({
            "id": "brake_bias",
            "category": "Frenos y Electrónica",
            "parameter_es": "Reparto de Frenada (Brake Bias)",
            "current_value": str(bb_curr or f"{curr_bb_val:.1f}%"),
            "recommended_value": f"{target_bb:.1f}%",
            "mock_apply_value": f"{target_bb:.1f}%",
            "setup_path": bb_path or ["Chassis", "Front", "BrakePressureBias"],
            "status": "matched" if bb_matched else "adjust",
            "priority": "high" if abs(curr_bb_val - target_bb) >= 0.8 else ("medium" if not bb_matched else "ok"),
            "reason_es": (
                "Más adelante = frenada recta y segura sin perder la cola; más atrás = ayuda a meter la trompa al soltar freno."
            ),
        })

        # 6. Electrónica (TC y ABS) cuando el carro dispone de ellos
        if car.has_tc:
            tc_path, tc_curr = find_garage_key(raw_setup, ("TcSetting", "TractionControl", "Tc1Setting"))
            curr_tc = int(round(parse_float_from_unit(tc_curr, 4)))
            target_tc = 4
            if comfort.balance_style == "safe":
                target_tc += 1
            elif comfort.balance_style == "agile":
                target_tc -= 1
            if is_wet:
                target_tc += 2
            elif track_temp >= 38.0:
                target_tc += 1
            if "exit_oversteer" in symptoms or "tires_overheating" in symptoms:
                target_tc += 1
            target_tc = max(1, min(9, target_tc))
            tc_matched = abs(curr_tc - target_tc) == 0
            checklist.append({
                "id": "traction_control",
                "category": "Frenos y Electrónica",
                "parameter_es": "Control de Tracción (TC1)",
                "current_value": str(tc_curr or curr_tc),
                "recommended_value": str(target_tc),
                "mock_apply_value": str(target_tc),
                "setup_path": tc_path or ["BrakesDriveUnit", "InCarDials", "TcSetting"],
                "status": "matched" if tc_matched else "adjust",
                "priority": "medium" if not tc_matched else "ok",
                "reason_es": "Protege la tracción trasera saliendo de curvas lentas según temperatura del asfalto y tu nivel de confort.",
            })

        if car.has_abs:
            abs_path, abs_curr = find_garage_key(raw_setup, ("AbsSetting", "ABS"))
            if abs_path is not None or not is_fixed:
                curr_abs = int(round(parse_float_from_unit(abs_curr, 4)))
                target_abs = 4
                if comfort.brake_stability == "high_stability":
                    target_abs += 1
                if is_wet:
                    target_abs += 2
                if "brake_lockup" in symptoms:
                    target_abs += 1
                target_abs = max(1, min(9, target_abs))
                abs_matched = abs(curr_abs - target_abs) == 0
                checklist.append({
                    "id": "abs_setting",
                    "category": "Frenos y Electrónica",
                    "parameter_es": "Nivel de Intervención ABS",
                    "current_value": str(abs_curr or curr_abs),
                    "recommended_value": str(target_abs),
                    "mock_apply_value": str(target_abs),
                    "setup_path": abs_path or ["BrakesDriveUnit", "InCarDials", "AbsSetting"],
                    "status": "matched" if abs_matched else "adjust",
                    "priority": "medium" if not abs_matched else "ok",
                    "reason_es": "Evita micro-bloqueos sobre baches o lluvia manteniendo direccionabilidad bajo frenada fuerte.",
                })

        # 7. Suspensión: Barras Estabilizadoras (Front ARB & Rear ARB) y Alturas/Rake (Open Setup)
        if not is_fixed:
            farb_path, farb_curr = find_garage_key(raw_setup, ("ArbBlades", "SwayBar", "ArbSetting", "ARB_Setting"), "Front")
            rarb_path, rarb_curr = find_garage_key(raw_setup, ("ArbBlades", "SwayBar", "ArbSetting", "ARB_Setting"), "Rear")

            curr_farb = int(round(parse_float_from_unit(farb_curr, 3)))
            curr_rarb = int(round(parse_float_from_unit(rarb_curr, 3)))

            target_farb = 3
            target_rarb = 3

            if comfort.balance_style == "safe":
                target_farb += 1
                target_rarb -= 1
            elif comfort.balance_style == "agile":
                target_farb -= 1
                target_rarb += 1

            if comfort.kerb_absorption == "soft" or track.kerb_severity == "aggressive" or track.bumpiness == "bumpy":
                target_farb -= 1
                target_rarb -= 1
            elif comfort.kerb_absorption == "stiff" and track.bumpiness == "smooth":
                target_farb += 1

            if is_wet:
                target_farb -= 2
                target_rarb -= 2

            if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                target_farb -= 1
            if "entry_oversteer" in symptoms:
                target_farb += 1
                target_rarb -= 1
            if "exit_oversteer" in symptoms:
                target_rarb -= 1
            if "kerb_bounce" in symptoms:
                target_farb -= 1
                target_rarb -= 1

            target_farb = max(1, min(6, target_farb))
            target_rarb = max(1, min(6, target_rarb))

            checklist.append({
                "id": "front_arb",
                "category": "Suspensión y Chasis",
                "parameter_es": "Barra Estabilizadora Delantera (Front ARB)",
                "current_value": str(farb_curr or curr_farb),
                "recommended_value": str(target_farb),
                "mock_apply_value": str(target_farb),
                "setup_path": farb_path or ["Chassis", "Front", "ArbBlades"],
                "status": "matched" if curr_farb == target_farb else "adjust",
                "priority": "medium" if curr_farb != target_farb else "ok",
                "reason_es": "Más blanda (número menor) da más mordida delantera en entrada y absorbe mejor los pianos.",
            })

            checklist.append({
                "id": "rear_arb",
                "category": "Suspensión y Chasis",
                "parameter_es": "Barra Estabilizadora Trasera (Rear ARB)",
                "current_value": str(rarb_curr or curr_rarb),
                "recommended_value": str(target_rarb),
                "mock_apply_value": str(target_rarb),
                "setup_path": rarb_path or ["Chassis", "Rear", "ArbBlades"],
                "status": "matched" if curr_rarb == target_rarb else "adjust",
                "priority": "high" if abs(curr_rarb - target_rarb) >= 2 else ("medium" if curr_rarb != target_rarb else "ok"),
                "reason_es": "Más blanda planta el eje trasero al acelerar y evita trompos; más firme ayuda a rotar el carro en mitad de curva.",
            })

            # Diferencial (si está presente o es GT3/GT4)
            diff_path, diff_curr = find_garage_key(raw_setup, ("DiffPreload", "Preload"))
            if diff_path is not None or car.category in ("GT3", "GT4"):
                curr_diff = int(round(parse_float_from_unit(diff_curr, 65)))
                target_diff = 65
                if comfort.balance_style == "safe":
                    target_diff += 15
                elif comfort.balance_style == "agile":
                    target_diff -= 15
                if is_wet:
                    target_diff -= 20
                if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                    target_diff -= 10
                if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                    target_diff += 10
                target_diff = max(20, min(120, int(round(target_diff / 5.0) * 5)))
                diff_matched = abs(curr_diff - target_diff) <= 5
                checklist.append({
                    "id": "diff_preload",
                    "category": "Suspensión y Chasis",
                    "parameter_es": "Precarga del Diferencial (Diff Preload)",
                    "current_value": str(diff_curr or f"{curr_diff} Nm"),
                    "recommended_value": f"{target_diff} Nm",
                    "mock_apply_value": f"{target_diff} Nm",
                    "setup_path": diff_path or ["Chassis", "Rear", "DiffPreload"],
                    "status": "matched" if diff_matched else "adjust",
                    "priority": "medium" if not diff_matched else "ok",
                    "reason_es": "Mayor precarga estabiliza el carro al soltar el acelerador; menor precarga permite girar libre en horquillas (y evita latigazos en mojado).",
                })

            # Altura trasera / Rake
            rrh_path, rrh_curr = find_garage_key(raw_setup, ("RideHeight",), "Rear")
            if rrh_path is not None:
                curr_rrh = parse_float_from_unit(rrh_curr, 68.0)
                target_rrh = 68.0
                if comfort.balance_style == "safe":
                    target_rrh -= 2.0
                elif comfort.balance_style == "agile":
                    target_rrh += 2.0
                if track.bumpiness == "bumpy" or track.kerb_severity == "aggressive" or "kerb_bounce" in symptoms:
                    target_rrh += 2.0
                if is_wet:
                    target_rrh += 3.0
                if "slow_straights" in symptoms and car.has_aero:
                    target_rrh -= 1.5
                target_rrh = round(target_rrh, 1)
                rrh_matched = abs(curr_rrh - target_rrh) <= 1.0
                checklist.append({
                    "id": "rear_ride_height",
                    "category": "Aerodinámica y Alturas",
                    "parameter_es": "Altura Trasera / Rake (Rear Ride Height)",
                    "current_value": str(rrh_curr or f"{curr_rrh:.1f} mm"),
                    "recommended_value": f"{target_rrh:.1f} mm",
                    "mock_apply_value": f"{target_rrh:.1f} mm",
                    "setup_path": rrh_path,
                    "status": "matched" if rrh_matched else "adjust",
                    "priority": "medium" if not rrh_matched else "ok",
                    "reason_es": "Controla el 'rake' (inclinación del piso): bajar atrás calma la cola en curvas rápidas; subir atrás da más giro o despeje en baches/lluvia.",
                })

            # 8. Alerón trasero (si el carro tiene aero)
            if car.has_aero:
                wing_path, wing_curr = find_garage_key(raw_setup, ("WingSetting", "WingAngle", "RearWing", "Wing_Angle"))
                curr_wing = int(round(parse_float_from_unit(wing_curr, 4)))
                wing_by_df = {
                    "ultra_low": 1,
                    "low": 3,
                    "medium": 5,
                    "high": 7,
                }
                target_wing = wing_by_df.get(track.downforce_level, 5)
                if comfort.balance_style == "safe":
                    target_wing += 1
                elif comfort.balance_style == "agile" and track.downforce_level != "ultra_low":
                    target_wing -= 1
                if track.altitude_m >= 600:
                    target_wing += 1
                if is_wet:
                    target_wing += 3
                if "slow_straights" in symptoms:
                    target_wing -= 1
                if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                    target_wing += 1
                target_wing = max(0, min(10, target_wing))
                wing_matched = curr_wing == target_wing
                checklist.append({
                    "id": "rear_wing",
                    "category": "Aerodinámica y Alturas",
                    "parameter_es": "Alerón Trasero (Rear Wing)",
                    "current_value": str(wing_curr or f"{curr_wing} deg"),
                    "recommended_value": f"{target_wing} deg",
                    "mock_apply_value": f"{target_wing} deg",
                    "setup_path": wing_path or ["Chassis", "Rear", "WingSetting"],
                    "status": "matched" if wing_matched else "adjust",
                    "priority": "high" if abs(curr_wing - target_wing) >= 2 else ("medium" if not wing_matched else "ok"),
                    "reason_es": f"Adaptado a pista de carga '{track.downforce_level}', viento ({wind_kmh:.0f} km/h) y estabilidad deseada.",
                })

        # 9. Calculadora Inteligente de Combustible
        lap_time_s = estimate_lap_time_seconds(car, track, wetness)
        measured_fpl = float(telemetry.get("measured_fuel_per_lap_liters") or 0.0)
        est_fpl = measured_fpl if measured_fpl > 0.2 else round(car.fuel_per_km_liters * track.length_km * (0.92 if is_wet else 1.0), 2)

        if comfort.session_goal == "qualy":
            race_laps = 3
            extra_laps = 1.2
            target_fuel = round((race_laps + extra_laps) * est_fpl, 1)
        else:
            race_laps = max(1, math.ceil((comfort.race_minutes * 60.0) / max(30.0, lap_time_s)))
            extra_laps = 1.4 + (0.6 if comfort.formation_lap else 0.0)
            target_fuel = round((race_laps + extra_laps) * est_fpl, 1)

        needs_pit_stop = target_fuel > car.tank_capacity_liters
        recommended_start_fuel = min(car.tank_capacity_liters, target_fuel)

        if not is_fixed:
            fuel_path, fuel_curr = find_garage_key(raw_setup, ("FuelLevel",))
            curr_fuel = parse_float_from_unit(fuel_curr, float(telemetry.get("fuel_level_liters") or 30.0))
            fuel_matched = abs(curr_fuel - recommended_start_fuel) <= max(1.8, est_fpl * 0.6)
            checklist.append({
                "id": "fuel_level",
                "category": "Combustible y Estrategia",
                "parameter_es": "Combustible Inicial (Fuel Level)",
                "current_value": str(fuel_curr or f"{curr_fuel:.1f} L"),
                "recommended_value": f"{recommended_start_fuel:.1f} L",
                "mock_apply_value": f"{recommended_start_fuel:.1f} L",
                "setup_path": fuel_path or ["Chassis", "Rear", "FuelLevel"],
                "status": "matched" if fuel_matched else "adjust",
                "priority": "critical" if curr_fuel < (target_fuel - est_fpl * 0.8) and not needs_pit_stop else ("medium" if not fuel_matched else "ok"),
                "reason_es": (
                    f"{'Clasificación ligera (4.2 vueltas)' if comfort.session_goal == 'qualy' else f'{race_laps} vueltas est. ({comfort.race_minutes} min) + margen seguro'} "
                    f"a ~{est_fpl:.2f} L/vuelta."
                    + (f" ¡Requiere parada en boxes! Total carrera: {target_fuel:.1f} L (tanque máx {car.tank_capacity_liters:.0f} L)." if needs_pit_stop else "")
                ),
            })

        # 10. Puntaje de Comodidad Actual del Garaje (0 - 100%)
        total_items = len(checklist)
        matched_items = sum(1 for item in checklist if item["status"] == "matched")
        penalty = 0
        for item in checklist:
            if item["status"] != "matched":
                if item["priority"] == "critical":
                    penalty += 22
                elif item["priority"] == "high":
                    penalty += 11
                else:
                    penalty += 6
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
                "total_fuel_needed_liters": target_fuel,
                "recommended_start_liters": recommended_start_fuel,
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
            tips.append("En lluvia busca agarre fuera de la trazada seca tradicional (donde hay menos goma resbaladiza) y frena un 15-20% antes.")
        elif track_temp >= 38.0:
            tips.append("Con asfalto tan caliente, evita girar el volante más de la cuenta (scrubbing): deslizar el frente disparará la temperatura superficial.")
        if comfort.balance_style == "safe":
            tips.append("Tu perfil está calibrado en 'Seguro y Estable': podrás atacar la frenada y abrir gas temprano con total confianza.")
        return tips
