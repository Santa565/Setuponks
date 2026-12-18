"""
Motor de Ingenieria Fisica, Inspeccion Tecnica, Ovalos y Combustible para Setuponks (v1.5.0).
Mejoras clave:
1. Guardian de Inspeccion Tecnica (`DriverSetupPassedTech`, deteccion de "Demasiado bajo" / "Too low", alturas minimas legales
   incluyendo Nordschleife 75.0/108.2 mm en 992.2 Cup y compensacion de hundimiento estatico por peso de combustible).
2. Direccion fisica real verificada con manuales oficiales iRacing:
   - `SpringPerchOffset` / `HeavePerchOffset` / `ThirdPerchOffset` / `ShockCollarOffset`: negativo (-) SUBE altura, positivo (+) BAJA altura.
   - `PushrodLengthOffset` / `PushrodLengthAdj` / `PushrodOffset` / `RideHeight`: positivo (+) SUBE altura, negativo (-) BAJA altura.
3. Fisica asimetrica real para Ovalos y Superspeedways (NASCAR Next Gen / Xfinity / Trucks / ARCA / Dallara IR18):
   - Presiones izquierdas (LF/LR) bajas y derechas (RF/RR) altas, `CrossWeight` (Wedge), `WeightJacker`, `ArbArm` (`P1..P5`) y amortiguadores.
4. Diferenciacion profunda entre `SETUP SAFE (SEGURO)` y `SETUP ESPORTS` (presiones, reparto de freno, TC1/TC2/ATH, ABS,
   barras ARB con escalas no lineales oficiales, convergencias Toe-In, amortiguadores LS/HS, diferencial, aleron, rake y margen de gasolina).
5. Calculadora de Combustible de alta precision: longitud real km + tiempo de vuelta real/SDK + formato oficial de carrera iRacing + tope BoP (`DriverCarMaxFuelPct`).
"""

from __future__ import annotations
import math
import re
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple

from iracing_connector import (
    distance_to_mm,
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
        "label": "Empuja de frente en el vertice (Mitad de curva)",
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
        "description": "Cuesta parar el carro en linea recta o bloqueas neumaticos facilmente.",
    },
    "slow_straights": {
        "label": "Falta velocidad punta en rectas",
        "phase": "Aero",
        "description": "Sientes mucho freno aerodinamico (drag) y te adelantan con facilidad en recta.",
    },
    "tires_overheating": {
        "label": "Neumaticos se derriten tras pocas vueltas",
        "phase": "Desgaste",
        "description": "El carro empieza rapido pero a las 5-6 vueltas resbala por exceso de temperatura.",
    },
}

WORD_STIFFNESS_SCALE_EN = ["Unhooked", "Soft", "Medium", "Firm", "Stiff"]
WORD_STIFFNESS_SCALE_ES = ["Desconectada", "Fina", "Blanda", "Media", "Firme", "Gruesa", "Dura"]
ARB_PAIR_SCALE = ["1-1", "2-1", "2-2", "3-2", "3-3", "4-3", "4-4", "5-4", "5-5", "6-5", "6-6"]
ARB_P_SCALE = ["P1", "P2", "P3", "P4", "P5"]
NON_STIFFNESS_ARB_WORDS = ("connected", "conectado", "disconnected", "desconectado")


@dataclass
class DriverComfortProfile:
    balance_style: str = "safe"  # "safe" | "balanced" | "esports" | "agile"
    kerb_absorption: str = "normal"  # "soft" | "normal" | "stiff"
    brake_stability: str = "high_stability"  # "high_stability" | "normal" | "trail_rotation"
    session_goal: str = "sprint"  # "qualy" | "sprint" | "endurance"
    race_minutes: int = 25
    use_official_race_duration: bool = True
    formation_lap: bool = True
    respect_sto_chassis: bool = False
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
    exclude_sections: Tuple[str, ...] = ("aerobalancecalc", "aerocalculator", "calculator"),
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

    for cand in lower_candidates:
        cand_matches = [
            (p, v)
            for (p, v) in matches
            if p[-1].lower() == cand or (substring_match and cand in p[-1].lower())
        ]
        if not cand_matches:
            continue
        if section_hint:
            hint_low = section_hint.lower()
            for p, v in cand_matches:
                if any(hint_low in seg.lower() for seg in p[:-1]):
                    return p, v
        else:
            return cand_matches[0]
        if not section_hint:
            return cand_matches[0]

    if section_hint:
        hint_low = section_hint.lower()
        for p, v in matches:
            if any(hint_low in seg.lower() for seg in p[:-1]):
                return p, v
        return None, None

    return matches[0]


def find_symmetric_pair_paths(
    tree: Dict[str, Any],
    primary_path: Optional[List[str]],
) -> List[List[str]]:
    """
    Si `primary_path` apunta a `LeftFront` o `LeftRear` (o `RightFront` / `RightRear`),
    encuentra su esquina hermana simetrica para mantener 50.0% CrossWeight en circuitos ruteros.
    """
    if not primary_path or len(primary_path) < 2:
        return []
    swaps = {
        "leftfront": "RightFront",
        "rightfront": "LeftFront",
        "leftrear": "RightRear",
        "rightrear": "LeftRear",
        "leftfrontdamper": "RightFrontDamper",
        "rightfrontdamper": "LeftFrontDamper",
        "leftreardamper": "RightRearDamper",
        "rightreardamper": "LeftRearDamper",
        "lf": "RF",
        "rf": "LF",
        "lr": "RR",
        "rr": "LR",
    }
    sibling_path = list(primary_path)
    replaced = False
    for idx, seg in enumerate(sibling_path[:-1]):
        low = seg.lower()
        if low in swaps:
            parent = get_value_at_path(tree, sibling_path[:idx])
            target_seg = swaps[low]
            if isinstance(parent, dict):
                actual_key = next((k for k in parent.keys() if str(k).lower() == target_seg.lower()), None)
                if actual_key is not None:
                    sibling_path[idx] = str(actual_key)
                    replaced = True
                    break
    if replaced and get_value_at_path(tree, sibling_path) is not None:
        return [sibling_path]
    return []


def find_editable_arb(
    tree: Dict[str, Any],
    section_hint: str,
) -> Tuple[Optional[List[str]], Optional[Any]]:
    arb_candidates = (
        "ArbAdj",
        "FarbSetting" if section_hint.lower() == "front" else "RarbSetting",
        "ArbSetting",
        "ARB_Setting",
        "BarBladePosition",
        "ArbArm",
        "SwayBar",
        "ArbStiffness",
        "ArbBlades",
        "AntiRollBar",
    )
    for key in arb_candidates:
        p, v = find_garage_key(tree, (key,), section_hint)
        if p is None:
            continue
        val_low = str(v or "").strip().lower()
        if key.lower() == "arbsetting" and val_low in NON_STIFFNESS_ARB_WORDS:
            continue
        return p, v
    return None, None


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
    "tirecompound": "Tipo de neumático",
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
    "frontaero": "Aerodinámica delantera",
    "rearaero": "Aerodinámica trasera",
    "chassis": "CHASIS",
    "front": "Parte Delantera",
    "frontarb": "Barra estabilizadora delantera",
    "reararb": "Barra estabilizadora trasera",
    "frontbrakes": "Parte Delantera / Frenos",
    "frontbrakeslights": "Parte Delantera",
    "rear": "Trasera",
    "general": "General",
    "incardials": "En cabina / Frenos",
    "incardialsandpowerclass": "En cabina",
    "incaradjustments": "Ajustes en cabina",
    "brakesincarmisc": "Frenos y Cabina",
    "brakesdriveunit": "FRENOS/UNIDAD MOTRIZ",
    "brakespec": "Especificaciones de los frenos",
    "fuel": "Combustible",
    "tractioncontrol": "Control de tracción",
    "reardiffspec": "Especificaciones del diferencial trasero",
    "gearsdifferential": "Diferencial",
    "drivetrain": "FRENOS/UNIDAD MOTRIZ",
    "differential": "Especificaciones del diferencial trasero",
    "suspension": "CHASIS",
    "dampers": "AMORTIGUADORES",
    "frontdampers": "Amortiguadores delanteros",
    "reardampers": "Amortiguadores traseros",
    "frontheave": "Desplazamiento vertical delantero",
    "frontroll": "Balanceo delantero",
    "rear3rd": "Tercer elemento trasero",
    "leftfrontdamper": "Amortiguador Delantero Izquierdo",
    "rightfrontdamper": "Amortiguador Delantero Derecho",
    "leftreardamper": "Amortiguador Trasero Izquierdo",
    "rightreardamper": "Amortiguador Trasero Derecho",
}


def format_location_es(
    path: Optional[List[str]],
    fallback: str,
    has_symmetric_pair: bool = False,
) -> str:
    if not path or len(path) < 2:
        return fallback
    translated: List[str] = []
    for seg in path[:-1]:
        low = seg.lower()
        if has_symmetric_pair and low in ("leftfront", "rightfront", "lf", "rf"):
            translated.append("Parte Delantera Izquierda y Derecha")
        elif has_symmetric_pair and low in ("leftrear", "rightrear", "lr", "rr"):
            translated.append("Parte Trasera Izquierda y Derecha")
        elif has_symmetric_pair and low in ("leftfrontdamper", "rightfrontdamper"):
            translated.append("Amortiguadores Delanteros (Izq y Der)")
        elif has_symmetric_pair and low in ("leftreardamper", "rightreardamper"):
            translated.append("Amortiguadores Traseros (Izq y Der)")
        else:
            translated.append(GARAGE_SEGMENT_ES.get(low, seg))
    return " › ".join(translated)


IRACING_PRESSURE_STEP_KPA = 6.89476 * 0.5  # 0.5 psi = 3.44738 kPa


def snap_kpa_to_iracing_step(target_kpa: float, min_cold_kpa: float) -> float:
    """
    Ajusta cualquier presion objetivo al escalon real de 0.5 psi (3.44738 kPa) del garaje de iRacing
    respetando estrictamente el minimo legal del vehiculo.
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


def resolve_pair_display_and_action(
    raw_setup: Dict[str, Any],
    primary_raw: str,
    primary_val: float,
    sibling_paths: List[List[str]],
    target_val: float,
    target_str: str,
    tolerance: float,
    unit_suffix: str,
    decimals: int = 1,
) -> Tuple[str, str]:
    if not sibling_paths:
        return primary_raw, build_numeric_action_label(primary_val, target_val, unit_suffix, decimals)
    sib_raw_obj = get_value_at_path(raw_setup, sibling_paths[0])
    if sib_raw_obj is None:
        return primary_raw, build_numeric_action_label(primary_val, target_val, unit_suffix, decimals)
    sib_raw = str(sib_raw_obj)
    sib_val = parse_float_from_unit(sib_raw, primary_val)
    p_ok = abs(primary_val - target_val) <= tolerance
    s_ok = abs(sib_val - target_val) <= tolerance
    asym = abs(primary_val - sib_val) > tolerance
    disp_curr = f"Izq {primary_raw} / Der {sib_raw}" if asym else primary_raw
    if p_ok and not s_ok:
        return disp_curr, f"Igualar Der: {build_numeric_action_label(sib_val, target_val, unit_suffix, decimals)}"
    if s_ok and not p_ok:
        return disp_curr, f"Igualar Izq: {build_numeric_action_label(primary_val, target_val, unit_suffix, decimals)}"
    if asym:
        return disp_curr, f"Igualar ambos a {target_str}"
    return disp_curr, build_numeric_action_label(primary_val, target_val, unit_suffix, decimals)


def _format_angle_deg(val: float, template_raw: str, decimals: int = 1) -> Tuple[str, str]:
    txt = str(template_raw or "-3.5°").strip()
    if "°" in txt:
        return f"{val:.{decimals}f}°", "°"
    if "grado" in txt.lower():
        return f"{val:.{decimals}f} grados", " grados"
    return f"{val:.{decimals}f} deg", " deg"


def estimate_lap_time_seconds(
    car: CarProfile,
    track: TrackProfile,
    wetness: int,
    is_oval: bool = False,
    oval_subtype: str = "",
) -> float:
    if is_oval:
        is_indy = car.category == "Formula" or "ir18" in car.car_id
        if oval_subtype == "superspeedway" or track.length_km >= 3.8:
            speed = 385.0 if is_indy else 315.0
        elif oval_subtype == "short_oval" or track.length_km < 1.65:
            speed = 215.0 if is_indy else 182.0
        else:
            speed = 325.0 if is_indy else 276.0
        return round((track.length_km / max(90.0, speed)) * 3600.0, 1)

    avg_speeds_kmh = {
        "Rookie/D": 144.0,
        "GT4": 164.0,
        "GT3": 184.0,
        "Cup": 178.0,
        "GTE": 196.0,
        "Formula": 172.0,
        "Prototype": 208.0,
        "Oval": 166.0,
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


def _format_damper_clicks(val: int, template_raw: str) -> Tuple[str, str]:
    txt = str(template_raw or "4 clics").strip()
    has_plus = txt.startswith("+")
    if "click" in txt.lower():
        word = "click" if abs(val) == 1 and "clicks" not in txt.lower() else "clicks"
        unit_lbl = " click"
    elif "clic" in txt.lower():
        word = "clics"
        unit_lbl = " clic"
    else:
        word = ""
        unit_lbl = " clic"
    num_str = f"{val:+d}" if (has_plus and val > 0) else f"{val}"
    formatted = f"{num_str} {word}".strip() if word else num_str
    return formatted, unit_lbl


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
        has_real_setup = isinstance(raw_setup, dict) and len(raw_setup) > 2

        car_info = snapshot.get("car") or {}
        track_info = snapshot.get("track") or {}
        cond = snapshot.get("conditions") or {}
        telemetry = snapshot.get("telemetry") or {}
        race_format = snapshot.get("race_format") or {}
        tech_state = snapshot.get("tech_state") or {}
        is_fixed = bool(snapshot.get("is_fixed_setup", False))

        car = resolve_car_profile(
            car_info.get("raw_car_path") or car_info.get("car_id", ""),
            car_info.get("name", ""),
            raw_setup,
        )
        track_type_str = str(track_info.get("track_type") or "")
        track = resolve_track_profile(
            track_info.get("track_id", ""),
            track_info.get("name", ""),
            float(track_info.get("length_km", 4.5)),
            int(track_info.get("altitude_m", 150)),
            track_type_str,
        )

        is_oval = bool(track_info.get("is_oval") or getattr(track, "is_oval", False))
        oval_subtype = str(track_info.get("oval_subtype") or ("superspeedway" if (is_oval and track.length_km >= 3.8) else ("short_oval" if (is_oval and track.length_km < 1.65) else "intermediate_oval")))

        track_temp = float(cond.get("track_temp_c", 26.0))
        wind_kmh = float(cond.get("wind_speed_kmh", 0.0))
        wetness = int(cond.get("track_wetness", 1))
        symptoms = set(comfort.active_symptoms or [])
        is_esports = comfort.balance_style in ("esports", "agile")
        is_safe = comfort.balance_style == "safe"

        loaded_name_low = str(snapshot.get("loaded_setup_name") or "").lower()
        auto_matched_sto = (
            ("setuponks_" in loaded_name_low or "para_esta_carrera_" in loaded_name_low)
            and (
                (is_esports and "esport" in loaded_name_low)
                or (is_safe and ("seguro" in loaded_name_low or "safe" in loaded_name_low))
                or ((not is_esports and not is_safe) and ("balance" in loaded_name_low or "_bal" in loaded_name_low))
            )
        )
        preserve_chassis = bool(comfort.respect_sto_chassis) or auto_matched_sto
        eff_safe = is_safe and not preserve_chassis
        eff_esports = is_esports and not preserve_chassis

        is_wet = wetness >= 4 and not is_oval
        alerts: List[Dict[str, str]] = []
        checklist: List[Dict[str, Any]] = []

        # ------------------------------------------------------------------
        # 1. Alertas de Pista, Clima y Reglas de Serie
        # ------------------------------------------------------------------
        if is_wet:
            alerts.append({
                "severity": "rain",
                "title": f"Lluvia activa en pista ({cond.get('track_wetness_label', 'Mojado')})",
                "detail": (
                    "Subimos presiones para evacuar agua, ablandamos barras estabilizadoras para ganar traccion "
                    "y suavizamos la entrega. Evita pianos pintados."
                ),
            })
        elif track_temp >= 38.0:
            alerts.append({
                "severity": "hot",
                "title": f"Asfalto muy caliente ({track_temp:.1f} °C)",
                "detail": (
                    f"Un setup estandar hecho a 25 °C subira de presion (+{track_temp - 25.0:.0f} °C extra en pista). "
                    "Ajustamos presiones en frio y estabilizamos el eje trasero."
                ),
            })
        elif track_temp <= 19.0:
            alerts.append({
                "severity": "cold",
                "title": f"Asfalto frio ({track_temp:.1f} °C)",
                "detail": "Mucho agarre una vez en ventana termica, pero extrema precaucion en las vueltas 1 y 2.",
            })

        if wind_kmh >= 20.0:
            alerts.append({
                "severity": "wind",
                "title": f"Viento fuerte ({wind_kmh:.0f} km/h)",
                "detail": "Con viento de cola en recta tendras menos freno aerodinamico: frena 10-15 m antes.",
            })

        if is_fixed:
            alerts.append({
                "severity": "fixed",
                "title": "Serie con Setup Fijo (Fixed Setup)",
                "detail": "El garaje mecanico esta bloqueado por iRacing; aqui tienes tus ajustes permitidos en cabina (Blackbox / Volante).",
            })

        recommended_base_sto = car.baseline_sto_wet if is_wet else car.baseline_sto_dry.get(track.downforce_level, "baseline.sto")

        # ------------------------------------------------------------------
        # 2. Calculo Inteligente de Combustible (ejecutado PRIMERO para conocer
        #    el delta de peso de gasolina antes de calcular alturas e inspeccion)
        # ------------------------------------------------------------------
        min_valid_lap = 12.0 if is_oval else 22.0
        best_lap_s = float(telemetry.get("best_lap_seconds") or 0.0)
        sdk_est_lap_s = float(car_info.get("driver_est_lap_s") or 0.0)
        if best_lap_s >= min_valid_lap:
            lap_time_s = round(best_lap_s, 2)
            lap_source_es = "telemetria real"
        elif sdk_est_lap_s >= min_valid_lap:
            lap_time_s = round(sdk_est_lap_s * (1.08 if is_wet else 1.0), 2)
            lap_source_es = "estimado SDK iRacing"
        else:
            lap_time_s = estimate_lap_time_seconds(car, track, wetness, is_oval=is_oval, oval_subtype=oval_subtype)
            lap_source_es = "modelo fisico km/velocidad"

        measured_fpl = float(telemetry.get("measured_fuel_per_lap_liters") or 0.0)
        if measured_fpl > 0.12:
            est_fpl = round(measured_fpl, 2)
        else:
            env_factor = (0.88 if oval_subtype == "superspeedway" else 0.94) if is_oval else (0.92 if is_wet else 1.0)
            est_fpl = round(car.fuel_per_km_liters * track.length_km * env_factor, 2)

        off_laps = int(race_format.get("official_race_laps") or 0)
        off_mins = float(race_format.get("official_race_minutes") or 0.0)
        has_off_race = bool(race_format.get("has_official_race") and (off_laps > 0 or off_mins > 0))

        if comfort.session_goal == "qualy":
            race_laps = 4 if is_oval else (2 if track.length_km >= 18.0 else 3)
            q_reserve_l = (0.20 if is_esports else 0.65) * min(est_fpl, 3.5 * car.fuel_per_km_liters)
            target_fuel_l = round(race_laps * est_fpl + q_reserve_l, 1)
            race_source_es = f"Clasificacion ({race_laps} vtas)"
        else:
            if comfort.use_official_race_duration and has_off_race:
                if off_laps > 0 and off_mins > 0:
                    laps_by_time = max(1, math.ceil((off_mins * 60.0) / max(12.0, lap_time_s)))
                    race_laps = min(off_laps, laps_by_time)
                    race_source_es = f"Carrera oficial ({race_laps} vtas / {off_mins:.0f} min)"
                elif off_laps > 0:
                    race_laps = off_laps
                    race_source_es = f"Carrera oficial ({off_laps} vtas)"
                else:
                    race_laps = max(1, math.ceil((off_mins * 60.0) / max(12.0, lap_time_s)))
                    race_source_es = f"Carrera oficial ({off_mins:.0f} min)"
            else:
                eff_minutes = (
                    int(car_info.get("default_series_minutes") or car.default_series_minutes)
                    if (comfort.use_official_race_duration and car_info.get("default_series_minutes"))
                    else comfort.race_minutes
                )
                race_laps = max(1, math.ceil((eff_minutes * 60.0) / max(12.0, lap_time_s)))
                race_source_es = (
                    f"Serie estandar ({eff_minutes} min)"
                    if (comfort.use_official_race_duration and car_info.get("default_series_minutes"))
                    else f"Duracion seleccionada ({eff_minutes} min)"
                )

            if comfort.formation_lap:
                formation_fuel_l = (
                    min(1.10 * est_fpl, 3.2 * car.fuel_per_km_liters)
                    if is_oval
                    else min(0.45 * est_fpl, 2.2 * car.fuel_per_km_liters)
                )
            else:
                formation_fuel_l = 0.0

            eff_res_km = min(track.length_km, 6.2)
            if is_esports:
                reserve_fuel_l = max(0.42 * car.fuel_per_km_liters * eff_res_km, 0.12 * est_fpl)
            elif is_safe:
                reserve_fuel_l = max(1.30 * car.fuel_per_km_liters * eff_res_km, 0.34 * est_fpl)
            else:
                reserve_fuel_l = max(0.85 * car.fuel_per_km_liters * eff_res_km, 0.22 * est_fpl)

            target_fuel_l = round(race_laps * est_fpl + formation_fuel_l + reserve_fuel_l, 1)

        raw_tank_l = float(car_info.get("tank_capacity_liters") or car.tank_capacity_liters)
        max_fuel_pct = float(car_info.get("max_fuel_pct") or 1.0)
        if max_fuel_pct <= 0:
            max_fuel_pct = 1.0
        effective_tank_l = float(car_info.get("effective_max_fuel_liters") or round(raw_tank_l * max_fuel_pct, 1))
        bop_limited = max_fuel_pct < 0.995
        needs_pit_stop = target_fuel_l > (effective_tank_l + 0.1)
        rec_start_l = round(min(effective_tank_l, target_fuel_l), 1)

        if bop_limited:
            alerts.append({
                "severity": "bop",
                "title": f"Limite BoP de tanque al {int(round(max_fuel_pct * 100))}% ({effective_tank_l:.1f} L max.)",
                "detail": (
                    f"La serie limita el tanque de {raw_tank_l:.0f} L a {effective_tank_l:.1f} L. "
                    + (
                        f"Necesitaras {target_fuel_l:.1f} L totales: sal con {rec_start_l:.1f} L y programa parada en boxes."
                        if needs_pit_stop
                        else f"Con {rec_start_l:.1f} L cubres la tanda dentro del limite legal."
                    )
                ),
            })

        fuel_path, fuel_curr = find_garage_key(raw_setup, ("FuelLevel", "Fuel"))
        curr_fuel_l = float(telemetry.get("fuel_level_liters") or 0.0)
        if fuel_curr is not None:
            curr_fuel_l = volume_to_liters(fuel_curr)
        base_fuel_raw = get_value_at_path(base_setup, fuel_path) if fuel_path else None
        base_fuel_l = volume_to_liters(base_fuel_raw) if base_fuel_raw is not None else curr_fuel_l
        fuel_delta_from_curr_l = rec_start_l - curr_fuel_l
        fuel_delta_from_base_l = rec_start_l - base_fuel_l

        # ------------------------------------------------------------------
        # 3. Compuesto de Neumaticos
        # ------------------------------------------------------------------
        comp_path, comp_curr = find_garage_key(raw_setup, ("TireCompound", "TireType"))
        if not is_fixed and not is_oval and car.has_wet_tire_compound and (comp_path is not None or not has_real_setup):
            curr_str = str(comp_curr or "Dry")
            curr_low = curr_str.lower()
            if "primary" not in curr_low and "alternate" not in curr_low:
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
                    "reason_es": "Pista mojada requiere neumatico de lluvia." if is_wet else "Pista seca requiere neumatico liso (Seco / Dry).",
                })

        # ------------------------------------------------------------------
        # 4. Presiones de las 4 Llantas (Asimetricas en Ovalo vs Ruteras)
        # ------------------------------------------------------------------
        tires_tel = telemetry.get("tires") or {}
        corner_specs = [
            ("LeftFront", "Presión inicial — Parte Delantera Izquierda", True, "left"),
            ("RightFront", "Presión inicial — Delantero Derecho", True, "right"),
            ("LeftRear", "Presión inicial — Parte Trasera Izquierda", False, "left"),
            ("RightRear", "Presión inicial — Trasero Derecho", False, "right"),
        ]

        if not is_fixed:
            if is_oval:
                # Detectar si el setup base ya trae presiones asimetricas de ovalo
                base_corner_kpa: Dict[str, float] = {}
                for ck, _, _, _ in corner_specs:
                    _, b_cdict = find_corner_dict_in_setup(base_setup, ck)
                    b_raw = b_cdict.get("StartingPressure") or b_cdict.get("ColdPressure")
                    bk = pressure_to_kpa(b_raw)
                    if bk > 50.0:
                        base_corner_kpa[ck] = bk

                b_left_avg = (
                    (base_corner_kpa.get("LeftFront", 0.0) + base_corner_kpa.get("LeftRear", 0.0)) / 2.0
                    if ("LeftFront" in base_corner_kpa and "LeftRear" in base_corner_kpa)
                    else 0.0
                )
                b_right_avg = (
                    (base_corner_kpa.get("RightFront", 0.0) + base_corner_kpa.get("RightRear", 0.0)) / 2.0
                    if ("RightFront" in base_corner_kpa and "RightRear" in base_corner_kpa)
                    else 0.0
                )
                has_asym_base = (b_right_avg - b_left_avg) >= 18.0

                def_left = car.superspeedway_left_cold_kpa if oval_subtype == "superspeedway" else car.oval_left_cold_kpa
                def_right = car.superspeedway_right_cold_kpa if oval_subtype == "superspeedway" else car.oval_right_cold_kpa
                min_oval_left = max(96.0, min(car.min_cold_kpa, def_left - 14.0))
                min_oval_right = max(min_oval_left + 27.5, def_right - 35.0)

                # Verificar si el usuario tenia las 4 ruedas iguales por error en un ovalo
                curr_ck_vals: List[float] = []
                for ck, _, _, _ in corner_specs:
                    _, cd = find_corner_dict_in_setup(raw_setup, ck)
                    cr = cd.get("StartingPressure") or cd.get("ColdPressure") or (tires_tel.get(ck) or {}).get("raw_starting")
                    ckv = pressure_to_kpa(cr)
                    if ckv > 50.0:
                        curr_ck_vals.append(ckv)
                if len(curr_ck_vals) == 4 and (max(curr_ck_vals) - min(curr_ck_vals)) < 12.0:
                    alerts.append({
                        "severity": "oval",
                        "title": "Presiones simetricas detectadas en pista de Ovalo",
                        "detail": (
                            "En ovalo giras siempre hacia la izquierda con fuerte apoyo en el peralte: "
                            "el lateral derecho (RF/RR) debe llevar mucha mas presion que el izquierdo (LF/LR)."
                        ),
                    })

                oval_temp_delta = track_temp - 32.0
                for corner_key, label_es, is_front, side in corner_specs:
                    cpath, cdict = find_corner_dict_in_setup(raw_setup, corner_key)
                    if has_real_setup and not cdict and not tires_tel.get(corner_key, {}).get("cold_kpa"):
                        continue

                    anchor_kpa = (
                        base_corner_kpa[corner_key]
                        if (has_asym_base and corner_key in base_corner_kpa)
                        else (def_left if side == "left" else def_right)
                    )
                    temp_adj = -(oval_temp_delta * (0.24 if side == "left" else 0.44))
                    mode_adj = 0.0
                    if is_safe:
                        if corner_key == "RightFront":
                            mode_adj += IRACING_PRESSURE_STEP_KPA
                        elif corner_key == "RightRear":
                            mode_adj -= IRACING_PRESSURE_STEP_KPA
                    elif is_esports:
                        if corner_key == "LeftRear":
                            mode_adj -= IRACING_PRESSURE_STEP_KPA
                        elif corner_key == "RightRear":
                            mode_adj += IRACING_PRESSURE_STEP_KPA
                        elif corner_key == "LeftFront":
                            mode_adj -= IRACING_PRESSURE_STEP_KPA * 0.5

                    if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                        if corner_key == "LeftFront":
                            mode_adj -= IRACING_PRESSURE_STEP_KPA
                        elif corner_key == "RightRear":
                            mode_adj += IRACING_PRESSURE_STEP_KPA
                    if "exit_oversteer" in symptoms or "entry_oversteer" in symptoms:
                        if corner_key == "RightRear":
                            mode_adj -= IRACING_PRESSURE_STEP_KPA

                    min_kpa_corner = min_oval_left if side == "left" else min_oval_right
                    p_kpa = snap_kpa_to_iracing_step(anchor_kpa + temp_adj + mode_adj, min_kpa_corner)

                    c_tel = tires_tel.get(corner_key) or {}
                    curr_raw = (
                        cdict.get("StartingPressure")
                        or cdict.get("ColdPressure")
                        or c_tel.get("raw_starting")
                        or f"{int(round(p_kpa))} kPa"
                    )
                    unit = detect_pressure_unit(curr_raw)
                    curr_kpa = pressure_to_kpa(curr_raw)
                    if curr_kpa <= 0 and float(c_tel.get("cold_kpa") or 0) > 0:
                        curr_kpa = float(c_tel["cold_kpa"])

                    matched = abs(curr_kpa - p_kpa) <= 2.1
                    target_formatted = format_pressure_in_unit(p_kpa, unit)
                    action = "Listo" if matched else build_pressure_clicks_action(curr_kpa, p_kpa, unit)
                    setup_key_name = "ColdPressure" if "ColdPressure" in cdict and "StartingPressure" not in cdict else "StartingPressure"
                    full_setup_path = (cpath + [setup_key_name]) if cpath else ["Tires", corner_key, "ColdPressure"]
                    hot_win = car.oval_target_hot_left_kpa if side == "left" else car.oval_target_hot_right_kpa

                    checklist.append({
                        "id": f"pressure_{corner_key.lower()}",
                        "category": "Neumáticos",
                        "garage_location_es": format_location_es(full_setup_path, f"NEUMÁTICOS › {corner_key}"),
                        "parameter_es": label_es,
                        "current_value": str(curr_raw) if str(curr_raw).strip() else format_pressure_in_unit(curr_kpa, unit),
                        "recommended_value": target_formatted,
                        "action_es": action,
                        "mock_apply_value": target_formatted,
                        "setup_path": full_setup_path,
                        "status": "matched" if matched else "adjust",
                        "priority": "critical" if abs(curr_kpa - p_kpa) >= 18.0 else ("high" if abs(curr_kpa - p_kpa) > 3.8 else ("medium" if not matched else "ok")),
                        "reason_es": (
                            f"Asimetria de Ovalo ({'lado interno baja presion para agarre mecanico' if side == 'left' else 'lado externo alta presion para soportar carga del peralte'}; "
                            f"objetivo caliente {hot_win[0]:.0f}-{hot_win[1]:.0f} kPa)."
                        ),
                    })
            else:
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
                        base_cold_kpa -= 2.2

                for corner_key, label_es, is_front, side in corner_specs:
                    cpath, cdict = find_corner_dict_in_setup(raw_setup, corner_key)
                    if has_real_setup and not cdict and not tires_tel.get(corner_key, {}).get("cold_kpa"):
                        continue

                    p_kpa = base_cold_kpa + (car.front_bias_offset_kpa if is_front else 0.0)
                    if not is_wet:
                        if track.loaded_side == "left_heavy" and side == "left":
                            p_kpa -= 1.5
                        elif track.loaded_side == "right_heavy" and side == "right":
                            p_kpa -= 1.5
                        if is_safe:
                            p_kpa += 1.6 if is_front else -1.6
                        elif is_esports:
                            p_kpa += -2.6 if is_front else 1.8

                    p_kpa = snap_kpa_to_iracing_step(p_kpa, car.min_cold_kpa)

                    c_tel = tires_tel.get(corner_key) or {}
                    curr_raw = (
                        cdict.get("StartingPressure")
                        or cdict.get("ColdPressure")
                        or c_tel.get("raw_starting")
                        or f"{int(round(snap_kpa_to_iracing_step(car.optimal_cold_26c_kpa, car.min_cold_kpa)))} kPa"
                    )
                    unit = detect_pressure_unit(curr_raw)
                    curr_kpa = pressure_to_kpa(curr_raw)
                    if curr_kpa <= 0 and float(c_tel.get("cold_kpa") or 0) > 0:
                        curr_kpa = float(c_tel["cold_kpa"])

                    matched = abs(curr_kpa - p_kpa) <= 2.1
                    target_formatted = format_pressure_in_unit(p_kpa, unit)
                    action = "Listo" if matched else build_pressure_clicks_action(curr_kpa, p_kpa, unit)

                    setup_key_name = "ColdPressure" if "ColdPressure" in cdict and "StartingPressure" not in cdict else "StartingPressure"
                    full_setup_path = (cpath + [setup_key_name]) if cpath else ["TiresAero", f"{corner_key}Tire", "StartingPressure"]

                    checklist.append({
                        "id": f"pressure_{corner_key.lower()}",
                        "category": "Neumáticos",
                        "garage_location_es": format_location_es(full_setup_path, f"NEUMÁTICOS › {corner_key}"),
                        "parameter_es": label_es,
                        "current_value": str(curr_raw) if str(curr_raw).strip() else format_pressure_in_unit(curr_kpa, unit),
                        "recommended_value": target_formatted,
                        "action_es": action,
                        "mock_apply_value": target_formatted,
                        "setup_path": full_setup_path,
                        "status": "matched" if matched else "adjust",
                        "priority": "high" if abs(curr_kpa - p_kpa) > 3.8 else ("medium" if not matched else "ok"),
                        "reason_es": (
                            f"Para asfalto a {track_temp:.1f} °C buscando {car.target_hot_kpa_min:.0f}-{car.target_hot_kpa_max:.0f} kPa "
                            f"({kpa_to_psi(car.target_hot_kpa_min)}-{kpa_to_psi(car.target_hot_kpa_max)} psi) en caliente."
                        ),
                    })

        # ------------------------------------------------------------------
        # 5. Reparto de Frenada (Brake Bias), TC1/TC2, Mapa Acelerador y ABS
        # ------------------------------------------------------------------
        bb_path, bb_curr = find_garage_key(raw_setup, ("BrakePressureBias", "FrontBrakeBias", "BrakeBias"))
        if bb_path is None:
            bb_path, bb_curr = find_garage_key(
                raw_setup,
                ("BrakePressureBias", "FrontBrakeBias"),
                substring_match=True,
                exclude_sections=("aerobalancecalc", "calculator"),
            )
        live_bb = live_controls.get("dc_brake_bias")
        if bb_path is not None or live_bb is not None or not has_real_setup:
            base_bb_raw = get_value_at_path(base_setup, bb_path) if bb_path else None
            anchor_bb = parse_float_from_unit(base_bb_raw, car.base_brake_bias)

            bb_delta = 0.0
            if not preserve_chassis:
                if eff_safe:
                    bb_delta += 0.6
                elif eff_esports:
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

            target_bb = round(max(car.min_brake_bias, min(car.max_brake_bias, anchor_bb + bb_delta)), 1)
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
                "reason_es": "Mas adelante estabiliza la frenada recta (Safe); mas atras ayuda a rotar hacia el vertice con trail-braking (Esports).",
            })

        # Control de Traccion Primario (TC1 / Gain / AbsTcEscSetting)
        tc_path, tc_curr = find_garage_key(
            raw_setup,
            ("TractionControlSetting1", "TcSetting", "Tc1Setting", "TractionControlGain", "AbsTcEscSetting", "TractionControl"),
        )
        live_tc = live_controls.get("dc_tc")
        tc_has_digits = tc_curr is None or bool(re.search(r"\d", str(tc_curr)))
        if car.has_tc and tc_has_digits and (tc_path is not None or live_tc is not None or not has_real_setup):
            raw_tc_str = str(tc_curr or "4")
            tc_suffix_match = re.search(r"(\s*\([^)]+\))", raw_tc_str)
            tc_suffix = tc_suffix_match.group(1) if tc_suffix_match else ""
            base_tc = int(round(parse_float_from_unit(get_value_at_path(base_setup, tc_path), 4)))
            tc_delta = 0
            if eff_safe:
                tc_delta += 1
            elif eff_esports:
                tc_delta -= 2
            if is_wet:
                tc_delta += 2
            elif track_temp >= 38.0:
                tc_delta += 1
            if "exit_oversteer" in symptoms or "tires_overheating" in symptoms:
                tc_delta += 1
            target_tc = max(1, min(10, base_tc + tc_delta))
            curr_tc = (
                int(round(float(live_tc)))
                if isinstance(live_tc, (int, float)) and live_tc > 0
                else int(round(parse_float_from_unit(tc_curr, base_tc)))
            )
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
                "reason_es": "Protege la traccion trasera al acelerar (Safe) o libera empuje sin corte electronico (Esports).",
            })

        # Control de Traccion Secundario (TC2 / Slip TCLO en GTP / TCR en GTE)
        tc2_path, tc2_curr = find_garage_key(
            raw_setup,
            ("TractionControlSlip", "TractionControlSetting2", "Tc2Setting"),
        )
        if car.has_tc and tc2_path is not None and re.search(r"\d", str(tc2_curr or "")):
            raw_tc2_str = str(tc2_curr)
            tc2_suffix_m = re.search(r"(\s*\([^)]+\))", raw_tc2_str)
            tc2_suffix = tc2_suffix_m.group(1) if tc2_suffix_m else ""
            base_tc2 = int(round(parse_float_from_unit(get_value_at_path(base_setup, tc2_path), 4)))
            tc2_delta = (1 if eff_safe else (-2 if eff_esports else 0)) + (2 if is_wet else 0) + (1 if "exit_oversteer" in symptoms else 0)
            target_tc2 = max(1, min(10, base_tc2 + tc2_delta))
            curr_tc2 = int(round(parse_float_from_unit(tc2_curr, base_tc2)))
            tc2_ok = curr_tc2 == target_tc2
            checklist.append({
                "id": "traction_control_2",
                "category": "Frenos y Cabina",
                "garage_location_es": format_location_es(tc2_path, "FRENOS/UNIDAD MOTRIZ › Control de tracción"),
                "parameter_es": "Deslizamiento / Corte de tracción secundario (TC2)",
                "current_value": f"{curr_tc2}{tc2_suffix}",
                "recommended_value": f"{target_tc2}{tc2_suffix}",
                "action_es": "Listo" if tc2_ok else build_numeric_action_label(curr_tc2, target_tc2, " clic", 0),
                "mock_apply_value": f"{target_tc2}{tc2_suffix}",
                "setup_path": tc2_path,
                "status": "matched" if tc2_ok else "adjust",
                "priority": "medium" if not tc2_ok else "ok",
                "reason_es": "Controla cuanto deslizamiento permite antes de cortar par motor (menor valor en Esports permite mas rotacion con gas).",
            })

        # Mapa de Acelerador (ATH en Porsche 992.2 Cup, ThrottleShape en GT3 / LMP3)
        thr_path, thr_curr = find_garage_key(
            raw_setup,
            ("ThrottleSetting", "ThrottleShapeSetting", "ThrottleShape"),
        )
        if not is_fixed and thr_path is not None and re.search(r"^\s*\d", str(thr_curr or "")):
            raw_thr_str = str(thr_curr)
            thr_suffix_m = re.search(r"(\s*\([^)]+\))", raw_thr_str)
            thr_suffix = thr_suffix_m.group(1) if thr_suffix_m else ""
            base_thr = int(round(parse_float_from_unit(get_value_at_path(base_setup, thr_path), 2)))
            curr_thr = int(round(parse_float_from_unit(thr_curr, base_thr)))
            if "ath" in raw_thr_str.lower() or car.car_id == "porsche9922cup":
                # Manual 992.2 Cup p.18: 1 (ATH) progresivo para traccion/lluvia, 2 (ATH) lineal directo
                target_thr = base_thr if (preserve_chassis and not is_wet and "exit_oversteer" not in symptoms) else (1 if (eff_safe or is_wet or "exit_oversteer" in symptoms) else 2)
            else:
                thr_delta = (1 if (eff_safe or is_wet) else (-1 if eff_esports else 0))
                target_thr = max(1, min(5, base_thr + thr_delta))
            thr_ok = curr_thr == target_thr
            checklist.append({
                "id": "throttle_map",
                "category": "Frenos y Cabina",
                "garage_location_es": format_location_es(thr_path, "CHASIS › En cabina"),
                "parameter_es": "Mapa del pedal de acelerador",
                "current_value": f"{curr_thr}{thr_suffix}",
                "recommended_value": f"{target_thr}{thr_suffix}",
                "action_es": "Listo" if thr_ok else f"Ajustar a {target_thr}{thr_suffix}",
                "mock_apply_value": f"{target_thr}{thr_suffix}",
                "setup_path": thr_path,
                "status": "matched" if thr_ok else "adjust",
                "priority": "low" if not thr_ok else "ok",
                "reason_es": "Entrega progresiva para evitar patinaje al abrir gas (Safe) vs mariposa lineal directa (Esports).",
            })

        # Asistencia ABS
        abs_path, abs_curr = find_garage_key(raw_setup, ("AbsSetting", "ABS"))
        live_abs = live_controls.get("dc_abs")
        if car.has_abs and (abs_path is not None or live_abs is not None or (not has_real_setup and not is_fixed)):
            raw_abs_str = str(abs_curr or "4")
            abs_suffix_match = re.search(r"(\s*\([^)]+\))", raw_abs_str)
            abs_suffix = abs_suffix_match.group(1) if abs_suffix_match else ""
            base_abs = int(round(parse_float_from_unit(get_value_at_path(base_setup, abs_path), 4)))
            abs_delta = (
                (0 if preserve_chassis else (1 if (eff_safe or comfort.brake_stability == "high_stability") else (-1 if eff_esports else 0)))
                + (2 if is_wet else 0)
                + (1 if "brake_lockup" in symptoms else 0)
            )
            target_abs = max(1, min(10, base_abs + abs_delta))
            curr_abs = (
                int(round(float(live_abs)))
                if isinstance(live_abs, (int, float)) and live_abs > 0
                else int(round(parse_float_from_unit(abs_curr, base_abs)))
            )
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
                "reason_es": "Mas intervencion evita planos en frenada fuerte (Safe); menos intervencion acorta distancia de frenado (Esports).",
            })

        # ------------------------------------------------------------------
        # 6. Parametros Especificos de Ovalo (`CrossWeight` via Collarin/Asiento LR o `%`, y `WeightJacker`)
        # ------------------------------------------------------------------
        if not is_fixed and is_oval:
            lr_wedge_path, lr_wedge_curr = find_garage_key(raw_setup, ("ShockCollarOffset", "SpringPerchOffset"), "LeftRear")
            cw_path, cw_curr = find_garage_key(raw_setup, ("CrossWeight",))
            if lr_wedge_path is not None and re.search(r"\d", str(lr_wedge_curr or "")):
                # En NASCAR Cup / Xfinity / Trucks `Peso cruzado (%)` es de solo lectura en el garaje:
                # el Wedge real con flechas `< >` se mueve en el asiento/collarin Trasero Izquierdo (LR):
                # mas negativo (-) mete precarga en diagonal LR+RF -> SUBE CrossWeight (Safe);
                # mas positivo (+) quita precarga en LR+RF -> BAJA CrossWeight y libera giro (Esports).
                curr_w_str = str(lr_wedge_curr)
                is_in_w = "in" in curr_w_str.lower() and "min" not in curr_w_str.lower()
                has_dec_w = "." in curr_w_str
                base_lr_w = parse_float_from_unit(get_value_at_path(base_setup, lr_wedge_path) or lr_wedge_curr, 0.0)
                curr_lr_w = parse_float_from_unit(curr_w_str, base_lr_w)
                delta_mm_w = 0.0
                if eff_safe:
                    delta_mm_w -= 2.0
                elif eff_esports:
                    delta_mm_w += 3.0
                if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                    delta_mm_w -= 2.0
                if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                    delta_mm_w += 2.0

                if is_in_w:
                    targ_lr_w = round(base_lr_w + (delta_mm_w / 25.4), 2)
                    w_tol = 0.03
                    targ_lr_str = f"{targ_lr_w:.2f} in"
                    w_unit_s, w_dec_s = " in", 2
                else:
                    w_dec_s = 1 if has_dec_w else 0
                    targ_lr_w = round(base_lr_w + delta_mm_w, w_dec_s)
                    w_tol = 0.45
                    targ_lr_str = f"{targ_lr_w:.1f} mm" if has_dec_w else f"{int(round(targ_lr_w))} mm"
                    w_unit_s = " mm"

                lr_w_ok = abs(curr_lr_w - targ_lr_w) <= w_tol
                cw_note = f" (Peso cruzado actual {cw_curr})" if (cw_curr and "%" in str(cw_curr)) else ""
                checklist.append({
                    "id": "cross_weight",
                    "category": "Suspensión y Chasis",
                    "garage_location_es": format_location_es(lr_wedge_path, "CHASIS › Parte Trasera Izquierda"),
                    "parameter_es": "Asiento del muelle — Solo Trasero Izquierdo (Ajusta Peso Cruzado / Wedge)",
                    "current_value": curr_w_str,
                    "recommended_value": targ_lr_str,
                    "action_es": "Listo" if lr_w_ok else build_numeric_action_label(curr_lr_w, targ_lr_w, w_unit_s, w_dec_s),
                    "mock_apply_value": targ_lr_str,
                    "setup_path": lr_wedge_path,
                    "status": "matched" if lr_w_ok else "adjust",
                    "priority": "high" if not lr_w_ok else "ok",
                    "reason_es": (
                        f"En NASCAR el porcentaje de Peso Cruzado es calculado{cw_note}: bajar (mas negativo) en Trasero Izquierdo "
                        "sube el Wedge y planta la cola (Safe); subirlo libera la rotacion en el centro (Esports)."
                    ),
                })
            elif cw_path is not None and "%" in str(cw_curr or ""):
                base_cw = parse_float_from_unit(get_value_at_path(base_setup, cw_path) or cw_curr, 54.5)
                curr_cw = parse_float_from_unit(cw_curr, base_cw)
                cw_delta = 0.0
                if eff_safe:
                    cw_delta += 0.5
                elif eff_esports:
                    cw_delta -= 0.6
                if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                    cw_delta += 0.4
                if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                    cw_delta -= 0.4
                target_cw = round(max(50.0, min(62.0, base_cw + cw_delta)), 1)
                cw_ok = abs(curr_cw - target_cw) <= 0.15
                target_cw_str = f"{target_cw:.1f}%"
                checklist.append({
                    "id": "cross_weight",
                    "category": "Suspensión y Chasis",
                    "garage_location_es": format_location_es(cw_path, "CHASIS › Parte Delantera"),
                    "parameter_es": "Peso cruzado (Cross Weight / Wedge)",
                    "current_value": str(cw_curr),
                    "recommended_value": target_cw_str,
                    "action_es": "Listo" if cw_ok else build_numeric_action_label(curr_cw, target_cw, "%", 1),
                    "mock_apply_value": target_cw_str,
                    "setup_path": cw_path,
                    "status": "matched" if cw_ok else "adjust",
                    "priority": "high" if not cw_ok else "ok",
                    "reason_es": "Ajuste maestro en Ovalo: subir Wedge planta la cola al entrar y acelerar (Safe); bajarlo libera rotacion en el vertice (Esports).",
                })

            wj_path, wj_curr = find_garage_key(raw_setup, ("WeightJacker",))
            if wj_path is not None:
                base_wj = int(round(parse_float_from_unit(get_value_at_path(base_setup, wj_path) or wj_curr, 0)))
                curr_wj = int(round(parse_float_from_unit(wj_curr, base_wj)))
                wj_delta = (-1 if eff_safe else (2 if eff_esports else 0))
                if "mid_understeer" in symptoms or "entry_understeer" in symptoms:
                    wj_delta += 1
                if "exit_oversteer" in symptoms or "entry_oversteer" in symptoms:
                    wj_delta -= 1
                target_wj = max(-10, min(10, base_wj + wj_delta))
                wj_ok = curr_wj == target_wj
                target_wj_str = str(target_wj)
                checklist.append({
                    "id": "weight_jacker",
                    "category": "Suspensión y Chasis",
                    "garage_location_es": format_location_es(wj_path, "CHASIS › Trasera"),
                    "parameter_es": "Weight Jacker (Balance diagonal en óvalo)",
                    "current_value": str(wj_curr),
                    "recommended_value": target_wj_str,
                    "action_es": "Listo" if wj_ok else build_numeric_action_label(curr_wj, target_wj, " clic", 0),
                    "mock_apply_value": target_wj_str,
                    "setup_path": wj_path,
                    "status": "matched" if wj_ok else "adjust",
                    "priority": "medium" if not wj_ok else "ok",
                    "reason_es": "En IndyCar de ovalo, positivo (+) ayuda a girar en aire sucio/trafico (Esports); negativo (-) asegura el eje trasero (Safe).",
                })

        # ------------------------------------------------------------------
        # 7. Suspension, Barras ARB, Convergencia (Toe-In), Amortiguadores y Diferencial
        # ------------------------------------------------------------------
        if not is_fixed:
            farb_path, farb_curr = find_editable_arb(raw_setup, "Front")
            rarb_path, rarb_curr = find_editable_arb(raw_setup, "Rear")

            farb_delta = 0
            rarb_delta = 0
            if eff_safe:
                if not is_wet:
                    farb_delta += 1
                rarb_delta -= 1
            elif eff_esports:
                farb_delta -= 1
                if not is_wet:
                    rarb_delta += 2
            if (not preserve_chassis and comfort.kerb_absorption == "soft") or "kerb_bounce" in symptoms:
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

            for arb_id, label_es, apath, acurr, adelta, custom_scale, reason_txt in (
                (
                    "front_arb",
                    "Ajuste de la barra estabilizadora (Parte Delantera)",
                    farb_path,
                    farb_curr,
                    farb_delta,
                    car.arb_front_scale,
                    "Mas blanda mete la trompa al vertice con rapidez (Esports); mas firme calma la entrada (Safe).",
                ),
                (
                    "rear_arb",
                    "Ajuste de la barra estabilizadora (Trasera)",
                    rarb_path,
                    rarb_curr,
                    rarb_delta,
                    car.arb_rear_scale,
                    "Mas blanda planta la traccion trasera (Safe); mas rigida hace rotar el chasis en mitad de curva (Esports).",
                ),
            ):
                if apath is None and has_real_setup:
                    continue
                base_raw = str(get_value_at_path(base_setup, apath) or acurr or "3").strip()
                curr_str = str(acurr if acurr is not None else "3").strip()

                pair_match = re.match(r"^(\d+)\s*-\s*(\d+)$", base_raw)
                p_scale_match = re.match(r"^P([1-5])$", base_raw, re.IGNORECASE)
                mm_arb_match = "mm" in base_raw.lower() and bool(re.search(r"\d", base_raw))
                matched_en = next((w for w in WORD_STIFFNESS_SCALE_EN if w.lower() in base_raw.lower()), None)
                matched_es = next((w for w in WORD_STIFFNESS_SCALE_ES if w.lower() in base_raw.lower()), None)

                if custom_scale and base_raw in custom_scale:
                    base_idx = custom_scale.index(base_raw)
                    targ_idx = max(0, min(len(custom_scale) - 1, base_idx + max(-2, min(2, adelta))))
                    target_str = custom_scale[targ_idx]
                    is_ok = curr_str == target_str
                    action_txt = "Listo" if is_ok else f"Ajustar a {target_str} (escala oficial {' -> '.join(custom_scale)})"
                elif p_scale_match:
                    norm_p = f"P{p_scale_match.group(1)}"
                    base_idx = ARB_P_SCALE.index(norm_p)
                    targ_idx = max(0, min(len(ARB_P_SCALE) - 1, base_idx + max(-2, min(2, adelta))))
                    target_str = ARB_P_SCALE[targ_idx]
                    is_ok = curr_str.upper() == target_str
                    action_txt = "Listo" if is_ok else f"Cambiar a {target_str}"
                elif pair_match:
                    norm_base_pair = f"{pair_match.group(1)}-{pair_match.group(2)}"
                    norm_curr_pair = re.sub(r"\s+", "", curr_str)
                    base_idx = ARB_PAIR_SCALE.index(norm_base_pair) if norm_base_pair in ARB_PAIR_SCALE else 4
                    targ_idx = max(0, min(len(ARB_PAIR_SCALE) - 1, base_idx + max(-3, min(3, adelta))))
                    target_str = ARB_PAIR_SCALE[targ_idx]
                    is_ok = norm_curr_pair == target_str
                    action_txt = "Listo" if is_ok else f"Ajustar a {target_str}"
                elif mm_arb_match:
                    base_mm = parse_float_from_unit(base_raw, 5.0)
                    curr_mm = parse_float_from_unit(curr_str, base_mm)
                    targ_mm = max(0.0, min(30.0, round((base_mm + max(-2, min(2, adelta)) * 5.0) / 5.0) * 5.0))
                    has_dec = "." in curr_str
                    target_str = f"{targ_mm:.1f} mm" if has_dec else f"{int(round(targ_mm))} mm"
                    is_ok = abs(curr_mm - targ_mm) <= 1.0
                    action_txt = "Listo" if is_ok else build_numeric_action_label(curr_mm, targ_mm, " mm", 1 if has_dec else 0)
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
                    key_low = apath[-1].lower() if apath else ""
                    if key_low == "arbadj" or base_num > 8:
                        max_arb = max(15, base_num)
                    elif key_low == "barbladeposition":
                        max_arb = 6
                    elif car.car_id == "bmwm2g87":
                        max_arb = 2
                    else:
                        max_arb = max(8, base_num)
                    targ_num = max(1, min(max_arb, base_num + max(-2, min(2, adelta))))
                    target_str = str(targ_num)
                    is_ok = curr_num == targ_num
                    action_txt = "Listo" if is_ok else build_numeric_action_label(curr_num, targ_num, " punto", 0)

                checklist.append({
                    "id": arb_id,
                    "category": "Suspensión y Chasis",
                    "garage_location_es": format_location_es(apath, "CHASIS › Suspensión"),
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

            # Convergencia Delantera y Trasera (Toe-In en circuitos ruteros)
            if not is_oval and has_real_setup:
                ftoe_path, ftoe_curr = find_garage_key(raw_setup, ("NetToeIn", "ToeIn"), "Front")
                if ftoe_path is not None and "mm" in str(ftoe_curr or "").lower():
                    ftoe_siblings = find_symmetric_pair_paths(raw_setup, ftoe_path)
                    per_wheel_f = len(ftoe_siblings) > 0
                    base_ftoe = parse_float_from_unit(get_value_at_path(base_setup, ftoe_path) or ftoe_curr, -1.5)
                    curr_ftoe = parse_float_from_unit(ftoe_curr, base_ftoe)
                    ftoe_step = 0.2 if per_wheel_f else 0.3
                    ftoe_delta = 0.0
                    if eff_safe:
                        ftoe_delta += ftoe_step
                    elif eff_esports:
                        ftoe_delta -= ftoe_step * 1.35
                    if "entry_understeer" in symptoms:
                        ftoe_delta -= ftoe_step
                    if "entry_oversteer" in symptoms:
                        ftoe_delta += ftoe_step
                    has_dec_ft = "." in str(ftoe_curr)
                    target_ftoe = round(max(-4.5, min(1.0, base_ftoe + ftoe_delta)), 1 if has_dec_ft else 0)
                    sib_ok_f = all(
                        abs(parse_float_from_unit(get_value_at_path(raw_setup, sp), curr_ftoe) - target_ftoe) <= 0.12
                        for sp in ftoe_siblings
                    )
                    ftoe_ok = abs(curr_ftoe - target_ftoe) <= 0.12 and sib_ok_f
                    plus_ft = "+" if (target_ftoe > 0 and str(ftoe_curr).strip().startswith("+")) else ""
                    target_ftoe_str = f"{plus_ft}{target_ftoe:.1f} mm" if has_dec_ft else f"{plus_ft}{int(round(target_ftoe))} mm"
                    disp_ftoe, act_ftoe = (
                        (str(ftoe_curr), "Listo")
                        if ftoe_ok
                        else resolve_pair_display_and_action(
                            raw_setup, str(ftoe_curr), curr_ftoe, ftoe_siblings, target_ftoe, target_ftoe_str, 0.12, " mm", 1 if has_dec_ft else 0
                        )
                    )
                    checklist.append({
                        "id": "front_toe",
                        "category": "Suspensión y Chasis",
                        "garage_location_es": format_location_es(ftoe_path, "CHASIS › Parte Delantera", len(ftoe_siblings) > 0),
                        "parameter_es": (
                            "Convergencia delantera (Ambas ruedas Izq y Der)"
                            if len(ftoe_siblings) > 0
                            else "Convergencia delantera (Toe-In)"
                        ),
                        "current_value": disp_ftoe,
                        "recommended_value": target_ftoe_str,
                        "action_es": act_ftoe,
                        "mock_apply_value": target_ftoe_str,
                        "setup_path": ftoe_path,
                        "secondary_setup_paths": ftoe_siblings,
                        "status": "matched" if ftoe_ok else "adjust",
                        "priority": "low" if not ftoe_ok else "ok",
                        "reason_es": "Mas divergencia negativa (-) afila la mordida inicial al girar (Esports); acercarla a cero calma el tren delantero en recta y frenada (Safe).",
                    })

                rtoe_path, rtoe_curr = find_garage_key(raw_setup, ("NetToeIn", "ToeIn"), "Rear")
                if rtoe_path is not None and "mm" in str(rtoe_curr or "").lower():
                    rtoe_siblings = find_symmetric_pair_paths(raw_setup, rtoe_path)
                    base_rtoe = parse_float_from_unit(get_value_at_path(base_setup, rtoe_path) or rtoe_curr, 1.0)
                    curr_rtoe = parse_float_from_unit(rtoe_curr, base_rtoe)
                    rtoe_delta = 0.0
                    if eff_safe or is_wet:
                        rtoe_delta += 0.3
                    elif eff_esports:
                        rtoe_delta -= 0.3
                    if "exit_oversteer" in symptoms or "entry_oversteer" in symptoms:
                        rtoe_delta += 0.3
                    min_rtoe = max(0.0, min(0.2, base_rtoe)) if base_rtoe >= 0.0 else base_rtoe - 0.3
                    has_dec_rt = "." in str(rtoe_curr)
                    target_rtoe = round(max(min_rtoe, min(3.5, base_rtoe + rtoe_delta)), 1 if has_dec_rt else 0)
                    sib_ok_r = all(
                        abs(parse_float_from_unit(get_value_at_path(raw_setup, sp), curr_rtoe) - target_rtoe) <= 0.12
                        for sp in rtoe_siblings
                    )
                    rtoe_ok = abs(curr_rtoe - target_rtoe) <= 0.12 and sib_ok_r
                    plus_rt = "+" if (target_rtoe >= 0 and str(rtoe_curr).strip().startswith("+")) else ""
                    target_rtoe_str = f"{plus_rt}{target_rtoe:.1f} mm" if has_dec_rt else f"{plus_rt}{int(round(target_rtoe))} mm"
                    disp_rtoe, act_rtoe = (
                        (str(rtoe_curr), "Listo")
                        if rtoe_ok
                        else resolve_pair_display_and_action(
                            raw_setup, str(rtoe_curr), curr_rtoe, rtoe_siblings, target_rtoe, target_rtoe_str, 0.12, " mm", 1 if has_dec_rt else 0
                        )
                    )
                    checklist.append({
                        "id": "rear_toe",
                        "category": "Suspensión y Chasis",
                        "garage_location_es": format_location_es(rtoe_path, "CHASIS › Trasera", len(rtoe_siblings) > 0),
                        "parameter_es": (
                            "Convergencia trasera (Ambas ruedas Izq y Der)"
                            if len(rtoe_siblings) > 0
                            else "Convergencia trasera (Toe-In)"
                        ),
                        "current_value": disp_rtoe,
                        "recommended_value": target_rtoe_str,
                        "action_es": act_rtoe,
                        "mock_apply_value": target_rtoe_str,
                        "setup_path": rtoe_path,
                        "secondary_setup_paths": rtoe_siblings,
                        "status": "matched" if rtoe_ok else "adjust",
                        "priority": "low" if not rtoe_ok else "ok",
                        "reason_es": "Mas convergencia positiva (+) sujeta la cola al frenar y dar gas (Safe); reducirla disminuye resistencia en recta y agiliza el giro (Esports).",
                    })

            # Amortiguadores (Compresion Baja Velocidad Delantera & Extension Baja Velocidad Trasera)
            if has_real_setup:
                fls_hint = "RightFront" if is_oval else "Front"
                fls_path, fls_curr = find_garage_key(
                    raw_setup,
                    ("LowSpeedCompressionDamping", "LsCompDamping", "LowSpeedComp", "LsCompression", "BumpStiffness", "DamperCompressionStiffness"),
                    fls_hint,
                )
                if fls_path is not None and re.search(r"\d", str(fls_curr or "")):
                    fls_siblings = [] if is_oval else find_symmetric_pair_paths(raw_setup, fls_path)
                    base_fls = int(round(parse_float_from_unit(get_value_at_path(base_setup, fls_path) or fls_curr, 5)))
                    curr_fls = int(round(parse_float_from_unit(fls_curr, base_fls)))
                    fls_delta = 0
                    if (not preserve_chassis and comfort.kerb_absorption == "soft") or "kerb_bounce" in symptoms or is_wet:
                        fls_delta -= 2
                    elif eff_safe:
                        fls_delta += 1
                    elif eff_esports:
                        fls_delta -= 2
                    if "entry_understeer" in symptoms:
                        fls_delta -= 1
                    min_fls = -30 if base_fls < 0 else (1 if "clics" in str(fls_curr).lower() and not str(fls_curr).strip().startswith("+") and base_fls <= 4 else 0)
                    max_fls = 0 if base_fls < 0 else max(16, base_fls + 4)
                    target_fls = max(min_fls, min(max_fls, base_fls + fls_delta))
                    target_fls_str, fls_unit = _format_damper_clicks(target_fls, str(fls_curr))
                    sib_ok_fls = all(
                        int(round(parse_float_from_unit(get_value_at_path(raw_setup, sp), curr_fls))) == target_fls
                        for sp in fls_siblings
                    )
                    fls_ok = (curr_fls == target_fls) and sib_ok_fls
                    disp_fls, act_fls = (
                        (str(fls_curr), "Listo")
                        if fls_ok
                        else resolve_pair_display_and_action(
                            raw_setup, str(fls_curr), float(curr_fls), fls_siblings, float(target_fls), target_fls_str, 0.4, fls_unit, 0
                        )
                    )
                    checklist.append({
                        "id": "front_ls_comp",
                        "category": "Suspensión y Chasis",
                        "garage_location_es": format_location_es(fls_path, "AMORTIGUADORES › Delanteros", len(fls_siblings) > 0),
                        "parameter_es": (
                            "Compresión a baja velocidad — Solo Delantero Derecho"
                            if is_oval
                            else (
                                "Compresión a baja velocidad — Delantera (Ambas ruedas Izq y Der)"
                                if len(fls_siblings) > 0
                                else "Compresión a baja velocidad (Delantera)"
                            )
                        ),
                        "current_value": disp_fls,
                        "recommended_value": target_fls_str,
                        "action_es": act_fls,
                        "mock_apply_value": target_fls_str,
                        "setup_path": fls_path,
                        "secondary_setup_paths": fls_siblings,
                        "status": "matched" if fls_ok else "adjust",
                        "priority": "low" if not fls_ok else "ok",
                        "reason_es": "Segun guia oficial de amortiguadores: bajar compresion delantera reduce el subviraje al entrar (Esports) y absorbe baches; subirla sostiene la plataforma en frenada (Safe).",
                    })

                rls_hint = "RightRear" if is_oval else "Rear"
                rls_path, rls_curr = find_garage_key(
                    raw_setup,
                    ("LowSpeedReboundDamping", "LsRbdDamping", "LowSpeedRebound", "LsRebound", "ReboundStiffness", "DamperReboundStiffness"),
                    rls_hint,
                )
                if rls_path is not None and re.search(r"\d", str(rls_curr or "")):
                    rls_siblings = [] if is_oval else find_symmetric_pair_paths(raw_setup, rls_path)
                    base_rls = int(round(parse_float_from_unit(get_value_at_path(base_setup, rls_path) or rls_curr, 6)))
                    curr_rls = int(round(parse_float_from_unit(rls_curr, base_rls)))
                    rls_delta = 0
                    if eff_safe:
                        rls_delta += 2
                    elif eff_esports:
                        rls_delta -= 2
                    if "entry_oversteer" in symptoms:
                        rls_delta += 2
                    if "entry_understeer" in symptoms:
                        rls_delta -= 1
                    min_rls = -30 if base_rls < 0 else 0
                    max_rls = 0 if base_rls < 0 else max(16, base_rls + 4)
                    target_rls = max(min_rls, min(max_rls, base_rls + rls_delta))
                    target_rls_str, rls_unit = _format_damper_clicks(target_rls, str(rls_curr))
                    sib_ok_rls = all(
                        int(round(parse_float_from_unit(get_value_at_path(raw_setup, sp), curr_rls))) == target_rls
                        for sp in rls_siblings
                    )
                    rls_ok = (curr_rls == target_rls) and sib_ok_rls
                    disp_rls, act_rls = (
                        (str(rls_curr), "Listo")
                        if rls_ok
                        else resolve_pair_display_and_action(
                            raw_setup, str(rls_curr), float(curr_rls), rls_siblings, float(target_rls), target_rls_str, 0.4, rls_unit, 0
                        )
                    )
                    checklist.append({
                        "id": "rear_ls_rbd",
                        "category": "Suspensión y Chasis",
                        "garage_location_es": format_location_es(rls_path, "AMORTIGUADORES › Traseros", len(rls_siblings) > 0),
                        "parameter_es": (
                            "Extensión (Rebound) a baja velocidad — Solo Trasero Derecho"
                            if is_oval
                            else (
                                "Extensión (Rebound) a baja velocidad — Trasera (Ambas ruedas Izq y Der)"
                                if len(rls_siblings) > 0
                                else "Extensión (Rebound) a baja velocidad (Trasera)"
                            )
                        ),
                        "current_value": disp_rls,
                        "recommended_value": target_rls_str,
                        "action_es": act_rls,
                        "mock_apply_value": target_rls_str,
                        "setup_path": rls_path,
                        "secondary_setup_paths": rls_siblings,
                        "status": "matched" if rls_ok else "adjust",
                        "priority": "low" if not rls_ok else "ok",
                        "reason_es": "Subir extension trasera frena la descarga de la cola y estabiliza en frenada (Safe); bajarla agiliza la rotacion hacia el vertice (Esports).",
                    })

            # Diferencial Trasero (ignora Differential_RcOnly cuando estamos en Ovalo)
            diff_excl = ("aerobalancecalc", "calculator", "differential_rconly") if is_oval else ("aerobalancecalc", "calculator")
            diff_path, diff_curr = find_garage_key(raw_setup, ("DiffPreload", "Preload"), exclude_sections=diff_excl)
            if diff_path is not None and any(seg.lower() in ("front", "frontarb", "reararb") for seg in diff_path[:-1]):
                # Evita confundir `FrontArb -> Preload` con el diferencial
                diff_path, diff_curr = None, None
            if diff_path is not None or (not has_real_setup and car.category in ("GT3", "GT4")):
                base_diff_raw = str(get_value_at_path(base_setup, diff_path) or diff_curr or "65 Nm")
                curr_diff_raw = str(diff_curr or base_diff_raw)
                is_lbft = "lb" in curr_diff_raw.lower() or "ft" in curr_diff_raw.lower()
                unit_lbl = " ft-lb" if is_lbft else " Nm"
                step_size = 4.0 if is_lbft else (2.0 if is_oval else 5.0)

                base_d = parse_float_from_unit(base_diff_raw, 65.0)
                curr_d = parse_float_from_unit(curr_diff_raw, base_d)
                d_steps = 0
                if eff_safe:
                    d_steps += 2
                elif eff_esports:
                    d_steps -= 3
                if is_wet:
                    d_steps -= 3
                if "entry_understeer" in symptoms or "mid_understeer" in symptoms:
                    d_steps -= 2
                if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                    d_steps += 2

                target_d = max(0.0, round((base_d + d_steps * step_size) / step_size) * step_size)
                diff_ok = abs(curr_d - target_d) <= step_size * 0.65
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
                    "reason_es": "Mas precarga estabiliza la transicion freno-gas (Safe); menos precarga libera el giro en el vertice (Esports).",
                })

        # ------------------------------------------------------------------
        # 8. Guardian de Inspeccion Tecnica + Alturas de Marcha / Perch / Pushrod + Aleron
        # ------------------------------------------------------------------
        is_nordschleife = track.track_id in ("nurburgring_combined", "nurburgring_nordschleife") or "nordschleife" in track.name.lower() or "gesamtstrecke" in track.name.lower()
        legal_min_front_rh = (
            car.nordschleife_min_front_rh_mm
            if (is_nordschleife and car.nordschleife_min_front_rh_mm > 0)
            else car.min_front_rh_mm
        )
        legal_min_rear_rh = (
            car.nordschleife_min_rear_rh_mm
            if (is_nordschleife and car.nordschleife_min_rear_rh_mm > 0)
            else car.min_rear_rh_mm
        )

        ride_heights_mm: Dict[str, float] = dict(tech_state.get("ride_heights_mm") or {})
        cambers_deg: Dict[str, float] = dict(tech_state.get("cambers_deg") or {})
        too_low_locs = list(tech_state.get("too_low_locations") or [])
        too_high_locs = list(tech_state.get("too_high_locations") or [])
        sdk_passed_tech = bool(tech_state.get("sdk_passed_tech", True))

        front_rh_candidates = [v for k, v in ride_heights_mm.items() if k in ("Front", "LeftFront", "RightFront") and v > 0]
        rear_rh_candidates = [v for k, v in ride_heights_mm.items() if k in ("Rear", "LeftRear", "RightRear") and v > 0]
        curr_front_rh_mm = min(front_rh_candidates) if front_rh_candidates else None
        curr_rear_rh_mm = min(rear_rh_candidates) if rear_rh_candidates else None

        front_cambers = [v for k, v in cambers_deg.items() if k in ("Front", "LeftFront", "RightFront")]
        rear_cambers = [v for k, v in cambers_deg.items() if k in ("Rear", "LeftRear", "RightRear")]
        worst_front_camber = min(front_cambers) if front_cambers else None
        worst_rear_camber = min(rear_cambers) if rear_cambers else None

        front_too_low_live = (
            any(loc in ("Front", "LeftFront", "RightFront") for loc in too_low_locs)
            or (not is_oval and legal_min_front_rh > 0 and curr_front_rh_mm is not None and curr_front_rh_mm < (legal_min_front_rh - 0.05))
        )
        rear_too_low_live = (
            any(loc in ("Rear", "LeftRear", "RightRear") for loc in too_low_locs)
            or (not is_oval and legal_min_rear_rh > 0 and curr_rear_rh_mm is not None and curr_rear_rh_mm < (legal_min_rear_rh - 0.05))
        )
        front_camber_illegal = (
            not is_oval
            and car.min_front_camber_deg is not None
            and worst_front_camber is not None
            and worst_front_camber < (car.min_front_camber_deg - 0.02)
        )
        rear_camber_illegal = (
            not is_oval
            and car.min_rear_camber_deg is not None
            and worst_rear_camber is not None
            and worst_rear_camber < (car.min_rear_camber_deg - 0.02)
        )

        any_tech_failure = (
            (not sdk_passed_tech)
            or front_too_low_live
            or rear_too_low_live
            or front_camber_illegal
            or rear_camber_illegal
            or bool(too_low_locs)
            or bool(too_high_locs)
        )
        tech_failures_es: List[str] = []
        if front_too_low_live:
            curr_f_txt = f"{curr_front_rh_mm:.1f} mm" if curr_front_rh_mm is not None else "Demasiado bajo"
            min_f_txt = f" (minimo legal {legal_min_front_rh:.1f} mm)" if legal_min_front_rh > 0 else ""
            tech_failures_es.append(f"Altura delantera ilegal: {curr_f_txt}{min_f_txt}.")
        if rear_too_low_live:
            curr_r_txt = f"{curr_rear_rh_mm:.1f} mm" if curr_rear_rh_mm is not None else "Demasiado bajo"
            min_r_txt = f" (minimo legal {legal_min_rear_rh:.1f} mm)" if legal_min_rear_rh > 0 else ""
            tech_failures_es.append(f"Altura trasera ilegal: {curr_r_txt}{min_r_txt}.")
        if front_camber_illegal and worst_front_camber is not None and car.min_front_camber_deg is not None:
            tech_failures_es.append(
                f"Angulo de caida delantera fuera de reglamento: {worst_front_camber:.1f}° (limite legal {car.min_front_camber_deg:.1f}°)."
            )
        if rear_camber_illegal and worst_rear_camber is not None and car.min_rear_camber_deg is not None:
            tech_failures_es.append(
                f"Angulo de caida trasera fuera de reglamento: {worst_rear_camber:.1f}° (limite legal {car.min_rear_camber_deg:.1f}°)."
            )
        if any_tech_failure and not tech_failures_es:
            tech_failures_es.append("iRacing reporta Inspeccion Tecnica fallida en el garaje actual; revisa las casillas criticas marcadas abajo.")

        fuel_sag_compensated = False

        if not is_fixed and not is_oval:
            # --- 8A. Altura / Perch / Pushrod DELANTERO (proteccion contra hundimiento por gasolina + ajuste fino) ---
            f_push_path, f_push_curr = find_garage_key(raw_setup, ("PushrodLengthOffset", "PushrodLengthAdj", "PushrodOffset"), "Front")
            f_perch_path, f_perch_curr = find_garage_key(raw_setup, ("SpringPerchOffset",), "Front")
            f_rh_path, f_rh_curr = find_garage_key(raw_setup, ("RideHeight", "FrontRideHeight"), "Front")

            if f_push_path is not None:
                f_use_path, f_use_curr, f_kind, f_pos_raises = f_push_path, f_push_curr, "pushrod", True
            elif f_perch_path is not None:
                f_use_path, f_use_curr, f_kind, f_pos_raises = f_perch_path, f_perch_curr, "perch", not car.perch_offset_lowers_rh
            else:
                f_use_path, f_use_curr, f_kind, f_pos_raises = f_rh_path, f_rh_curr, "rh", True

            # Predecir altura delantera estatica tras aplicar la gasolina recomendada
            pred_front_rh = (
                curr_front_rh_mm - max(0.0, fuel_delta_from_curr_l) * car.front_fuel_sag_mm_per_l
                if curr_front_rh_mm is not None
                else None
            )
            safe_front_floor = (legal_min_front_rh + (1.2 if is_safe else 0.7)) if legal_min_front_rh > 0 else 0.0
            needed_front_lift_mm = (
                max(0.0, safe_front_floor - pred_front_rh)
                if (pred_front_rh is not None and safe_front_floor > 0)
                else (2.0 if front_too_low_live else 0.0)
            )
            if needed_front_lift_mm > 0.25 and fuel_delta_from_curr_l > 3.0:
                fuel_sag_compensated = True

            if f_use_path is not None and (front_too_low_live or needed_front_lift_mm > 0.2 or f_kind in ("perch", "pushrod")):
                f_siblings = find_symmetric_pair_paths(raw_setup, f_use_path)
                base_f_raw = str(get_value_at_path(base_setup, f_use_path) or f_use_curr)
                curr_f_raw = str(f_use_curr)
                f_is_in = "in" in curr_f_raw.lower() and "min" not in curr_f_raw.lower()

                desired_f_rh_delta_mm = 0.25 if eff_safe else (-0.25 if eff_esports else 0.0)
                if (not preserve_chassis and track.bumpiness == "bumpy") or "kerb_bounce" in symptoms or is_wet:
                    desired_f_rh_delta_mm += 0.75
                # Jamas permitir que el delta deseado baje la altura predicha por debajo del piso seguro legal
                if pred_front_rh is not None and safe_front_floor > 0:
                    base_f_rh_est = pred_front_rh + max(0.0, fuel_delta_from_curr_l - max(0.0, fuel_delta_from_base_l)) * car.front_fuel_sag_mm_per_l
                    if (base_f_rh_est + desired_f_rh_delta_mm) < safe_front_floor:
                        desired_f_rh_delta_mm = max(desired_f_rh_delta_mm, safe_front_floor - base_f_rh_est)
                elif front_too_low_live:
                    desired_f_rh_delta_mm = max(desired_f_rh_delta_mm, 2.0)

                base_f_val = parse_float_from_unit(base_f_raw, 0.0)
                if f_siblings:
                    base_sib_raw = get_value_at_path(base_setup, f_siblings[0])
                    if base_sib_raw is not None:
                        base_sib_val = parse_float_from_unit(base_sib_raw, base_f_val)
                        base_f_val = round(((base_f_val + base_sib_val) / 2.0) * 4.0) / 4.0 if f_kind == "perch" else round((base_f_val + base_sib_val) / 2.0, 2)
                curr_f_val = parse_float_from_unit(curr_f_raw, base_f_val)
                anchor_f_val = curr_f_val if front_too_low_live else base_f_val
                eff_f_rh_lift = max(desired_f_rh_delta_mm, needed_front_lift_mm) if front_too_low_live else desired_f_rh_delta_mm

                f_sign = 1.0 if f_pos_raises else -1.0
                if f_kind == "perch":
                    raw_adj_mm = f_sign * (eff_f_rh_lift / 1.15)
                    snapped_adj_mm = round(raw_adj_mm * 4.0) / 4.0
                elif f_kind == "pushrod":
                    snapped_adj_mm = round(f_sign * eff_f_rh_lift * 2.0) / 2.0
                else:
                    snapped_adj_mm = round(f_sign * eff_f_rh_lift, 1)

                if f_is_in:
                    targ_f_val = round(anchor_f_val + (snapped_adj_mm / 25.4), 2)
                    f_tol = 0.03
                    targ_f_str = f"{targ_f_val:.2f} in"
                    f_dec = 2
                    f_unit = " in"
                else:
                    f_dec = 2 if (f_kind == "perch" and re.search(r"\.\d{2}", curr_f_raw)) else 1
                    targ_f_val = round(anchor_f_val + snapped_adj_mm, f_dec)
                    f_tol = 0.18 if f_kind == "perch" else 0.45
                    targ_f_str = f"{targ_f_val:.{f_dec}f} mm"
                    f_unit = " mm"

                sib_f_ok = all(
                    abs(parse_float_from_unit(get_value_at_path(raw_setup, sp), curr_f_val) - targ_f_val) <= f_tol
                    for sp in f_siblings
                )
                f_ok = (abs(curr_f_val - targ_f_val) <= f_tol) and sib_f_ok and (not front_too_low_live)
                if front_too_low_live and abs(curr_f_val - targ_f_val) <= f_tol:
                    # Forzar correccion adicional si aun esta en rojo "Demasiado bajo"
                    extra_step = (0.04 if f_is_in else (0.75 if f_kind == "perch" else 1.5)) * f_sign
                    targ_f_val = round(curr_f_val + extra_step, f_dec)
                    targ_f_str = f"{targ_f_val:.2f} in" if f_is_in else f"{targ_f_val:.{f_dec}f} mm"
                    f_ok = False

                f_pair_tag = " (Ambas ruedas Izq y Der)" if len(f_siblings) > 0 else ""
                f_param_label = (
                    f"Desviación de barra de empuje delantera{f_pair_tag}"
                    if f_kind == "pushrod"
                    else (f"Desviación del asiento del muelle — Delantero{f_pair_tag}" if f_kind == "perch" else f"Altura de marcha delantera{f_pair_tag}")
                )
                disp_f_rh, act_f_rh = (
                    (curr_f_raw, "Listo")
                    if f_ok
                    else resolve_pair_display_and_action(
                        raw_setup, curr_f_raw, curr_f_val, f_siblings, targ_f_val, targ_f_str, f_tol, f_unit, f_dec
                    )
                )
                checklist.append({
                    "id": "front_ride_height",
                    "category": "Aerodinámica y Alturas",
                    "garage_location_es": format_location_es(f_use_path, "CHASIS › Parte Delantera", len(f_siblings) > 0),
                    "parameter_es": f_param_label,
                    "current_value": disp_f_rh,
                    "recommended_value": targ_f_str,
                    "action_es": act_f_rh,
                    "mock_apply_value": targ_f_str,
                    "setup_path": f_use_path,
                    "secondary_setup_paths": f_siblings,
                    "status": "matched" if f_ok else "adjust",
                    "priority": "critical" if (front_too_low_live or needed_front_lift_mm > 0.3) and not f_ok else ("low" if not f_ok else "ok"),
                    "reason_es": (
                        "Compensa el peso de combustible y garantiza superar la altura minima legal de Inspeccion Tecnica "
                        + ("(en asiento de muelle, valores mas negativos SUBEN el coche)." if not f_pos_raises else "(valores mas altos SUBEN la trompa).")
                    ),
                })

            # --- 8B. Altura / Perch / Pushrod TRASERO (Rake + Guardian de Inspeccion Tecnica) ---
            r_push_path, r_push_curr = find_garage_key(raw_setup, ("PushrodLengthOffset", "PushrodLengthAdj", "PushrodOffset"), "Rear")
            r_perch_path, r_perch_curr = find_garage_key(raw_setup, ("SpringPerchOffset",), "Rear")
            r_rh_path, r_rh_curr = find_garage_key(raw_setup, ("RideHeight", "RearRideHeight"), "Rear")

            if r_push_path is not None:
                use_path, use_curr, r_kind, r_pos_raises = r_push_path, r_push_curr, "pushrod", True
            elif r_perch_path is not None:
                use_path, use_curr, r_kind, r_pos_raises = r_perch_path, r_perch_curr, "perch", not car.perch_offset_lowers_rh
            else:
                use_path, use_curr, r_kind, r_pos_raises = r_rh_path, r_rh_curr, "rh", True

            if use_path is not None:
                r_siblings = find_symmetric_pair_paths(raw_setup, use_path)
                base_rrh_raw = str(get_value_at_path(base_setup, use_path) or use_curr)
                curr_rrh_raw = str(use_curr)
                is_inches = "in" in curr_rrh_raw.lower() and "min" not in curr_rrh_raw.lower()

                pred_rear_rh = (
                    curr_rear_rh_mm - max(0.0, fuel_delta_from_curr_l) * car.rear_fuel_sag_mm_per_l
                    if curr_rear_rh_mm is not None
                    else None
                )
                safe_rear_floor = (legal_min_rear_rh + (1.2 if is_safe else 1.8)) if legal_min_rear_rh > 0 else 0.0
                needed_rear_lift_mm = (
                    max(0.0, safe_rear_floor - pred_rear_rh)
                    if (pred_rear_rh is not None and safe_rear_floor > 0)
                    else (2.2 if rear_too_low_live else 0.0)
                )
                if needed_rear_lift_mm > 0.25 and fuel_delta_from_curr_l > 3.0:
                    fuel_sag_compensated = True

                # Delta deseado de ALTURA FISICA TRASERA (positivo = mas rake / rotacion; negativo = menos rake / mas plantado)
                desired_rh_delta_mm = 0.0
                if eff_safe:
                    desired_rh_delta_mm = -1.5 if r_kind != "perch" else 0.35
                elif eff_esports:
                    desired_rh_delta_mm = 3.0 if r_kind != "perch" else 1.5
                if (not preserve_chassis and track.bumpiness == "bumpy") or "kerb_bounce" in symptoms:
                    desired_rh_delta_mm += 1.5 if r_kind != "perch" else 0.6
                if is_wet:
                    desired_rh_delta_mm += 2.5 if r_kind != "perch" else 0.9
                if "slow_straights" in symptoms and car.has_aero:
                    desired_rh_delta_mm -= 1.0 if r_kind != "perch" else 0.3

                # Nunca permitir que el ajuste de rake baje la altura trasera por debajo del minimo legal + margen!
                if pred_rear_rh is not None and safe_rear_floor > 0:
                    base_r_rh_est = pred_rear_rh + max(0.0, fuel_delta_from_curr_l - max(0.0, fuel_delta_from_base_l)) * car.rear_fuel_sag_mm_per_l
                    if (base_r_rh_est + desired_rh_delta_mm) < safe_rear_floor:
                        desired_rh_delta_mm = max(desired_rh_delta_mm, safe_rear_floor - base_r_rh_est)
                elif rear_too_low_live:
                    desired_rh_delta_mm = max(desired_rh_delta_mm, 2.2)

                base_val = parse_float_from_unit(base_rrh_raw, 68.0)
                if r_siblings:
                    base_rsib_raw = get_value_at_path(base_setup, r_siblings[0])
                    if base_rsib_raw is not None:
                        base_rsib_val = parse_float_from_unit(base_rsib_raw, base_val)
                        base_val = round(((base_val + base_rsib_val) / 2.0) * 4.0) / 4.0 if r_kind == "perch" else round((base_val + base_rsib_val) / 2.0, 2)
                curr_val = parse_float_from_unit(curr_rrh_raw, base_val)
                anchor_val = curr_val if rear_too_low_live else base_val
                eff_r_lift = max(desired_rh_delta_mm, needed_rear_lift_mm) if rear_too_low_live else desired_rh_delta_mm

                r_sign = 1.0 if r_pos_raises else -1.0
                if r_kind == "perch":
                    # Manual 992.2 Cup: +1 mm perch BAJA ~1.2 mm RH; -1 mm perch SUBE ~1.2 mm RH
                    param_delta_mm = round((r_sign * (eff_r_lift / 1.15)) * 4.0) / 4.0
                elif r_kind == "pushrod":
                    param_delta_mm = round((r_sign * eff_r_lift * 0.75) * 2.0) / 2.0
                else:
                    param_delta_mm = round(r_sign * eff_r_lift, 1)

                if is_inches:
                    target_val = round(anchor_val + (param_delta_mm / 25.4), 2)
                    r_tol = 0.05
                    target_rrh_str = f"{target_val:.2f} in"
                    r_dec = 2
                    r_unit = " in"
                else:
                    r_dec = 2 if (r_kind == "perch" and re.search(r"\.\d{2}", curr_rrh_raw)) else 1
                    target_val = round(anchor_val + param_delta_mm, r_dec)
                    r_tol = 0.20 if r_kind == "perch" else (0.45 if r_kind == "pushrod" else 1.1)
                    target_rrh_str = f"{target_val:.{r_dec}f} mm"
                    r_unit = " mm"

                sib_r_ok = all(
                    abs(parse_float_from_unit(get_value_at_path(raw_setup, sp), curr_val) - target_val) <= r_tol
                    for sp in r_siblings
                )
                rrh_ok = (abs(curr_val - target_val) <= r_tol) and sib_r_ok and (not rear_too_low_live)
                if rear_too_low_live and abs(curr_val - target_val) <= r_tol:
                    extra_r = (0.05 if is_inches else (1.00 if r_kind == "perch" else 2.0)) * r_sign
                    target_val = round(curr_val + extra_r, r_dec)
                    target_rrh_str = f"{target_val:.2f} in" if is_inches else f"{target_val:.{r_dec}f} mm"
                    rrh_ok = False

                disp_rrh, action_rrh = (
                    (curr_rrh_raw, "Listo")
                    if rrh_ok
                    else resolve_pair_display_and_action(
                        raw_setup, curr_rrh_raw, curr_val, r_siblings, target_val, target_rrh_str, r_tol, r_unit, r_dec
                    )
                )
                r_pair_tag = " (Ambas ruedas Izq y Der)" if len(r_siblings) > 0 else ""
                r_param_label = (
                    f"Desviación de barra de empuje trasera (Rake){r_pair_tag}"
                    if r_kind == "pushrod"
                    else (f"Desviación del asiento del muelle — Trasero{r_pair_tag}" if r_kind == "perch" else f"Altura de marcha trasera (Rake){r_pair_tag}")
                )
                r_reason = (
                    "En asiento de muelle, valores mas negativos (-) SUBEN la cola para ganar rake legal sin fallar Inspeccion Tecnica."
                    if not r_pos_raises
                    else "Mayor altura trasera (rake) da rotacion agresiva en curva (Esports); menor rake planta la cola (Safe)."
                )

                checklist.append({
                    "id": "rear_ride_height",
                    "category": "Aerodinámica y Alturas",
                    "garage_location_es": format_location_es(use_path, "CHASIS › Parte Trasera Izquierda / Trasero Derecho", len(r_siblings) > 0),
                    "parameter_es": r_param_label,
                    "current_value": disp_rrh,
                    "recommended_value": target_rrh_str,
                    "action_es": action_rrh,
                    "mock_apply_value": target_rrh_str,
                    "setup_path": use_path,
                    "secondary_setup_paths": r_siblings,
                    "status": "matched" if rrh_ok else "adjust",
                    "priority": "critical" if rear_too_low_live and not rrh_ok else ("medium" if not rrh_ok else "ok"),
                    "reason_es": r_reason,
                })

            # --- 8B-bis. Guardian de Angulos de Caida (Camber) Delantera y Trasera ---
            for cam_id, cam_hint, min_legal_cam, cam_illegal, cam_label_es in (
                ("front_camber", "Front", car.min_front_camber_deg, front_camber_illegal, "Caída (Camber) — Delantera (Ambas ruedas Izq y Der)"),
                ("rear_camber", "Rear", car.min_rear_camber_deg, rear_camber_illegal, "Caída (Camber) — Trasera (Ambas ruedas Izq y Der)"),
            ):
                cam_path, cam_curr = find_garage_key(raw_setup, ("Camber",), cam_hint)
                if cam_path is None or not re.search(r"\d", str(cam_curr or "")):
                    continue
                cam_siblings = find_symmetric_pair_paths(raw_setup, cam_path)
                curr_cam_raw = str(cam_curr)
                curr_cam_l = parse_float_from_unit(curr_cam_raw, -3.0)
                sib_cam_raw_obj = get_value_at_path(raw_setup, cam_siblings[0]) if cam_siblings else None
                curr_cam_r = parse_float_from_unit(sib_cam_raw_obj, curr_cam_l) if sib_cam_raw_obj is not None else curr_cam_l
                cam_asym = abs(curr_cam_l - curr_cam_r) >= 0.14
                near_legal_cliff = (
                    min_legal_cam is not None
                    and min(curr_cam_l, curr_cam_r) <= (min_legal_cam + 0.08)
                )
                if not (cam_illegal or cam_asym or near_legal_cliff):
                    continue

                base_cam_raw = str(get_value_at_path(base_setup, cam_path) or curr_cam_raw)
                base_cam_l = parse_float_from_unit(base_cam_raw, curr_cam_l)
                base_cam_r_obj = get_value_at_path(base_setup, cam_siblings[0]) if cam_siblings else None
                base_cam_r = parse_float_from_unit(base_cam_r_obj, base_cam_l) if base_cam_r_obj is not None else base_cam_l
                base_cam_avg = round((base_cam_l + base_cam_r) / 2.0, 1)

                if min_legal_cam is not None:
                    # Margen cinematico contra cambios de altura/combustible: +0.2 deg en Safe, +0.1 deg en Esports/Neutro
                    safety_buf_deg = 0.2 if (is_safe or comfort.session_goal == "endurance") else 0.1
                    floor_cam = round(min_legal_cam + safety_buf_deg, 1)
                    desired_cam = base_cam_avg + (0.2 if is_safe else 0.0)
                    target_cam = round(min(-0.5, max(floor_cam, desired_cam)), 1)
                else:
                    target_cam = round(min(-0.5, base_cam_avg), 1)

                target_cam_str, cam_unit = _format_angle_deg(target_cam, curr_cam_raw, 1)
                cam_tol = 0.06
                cam_ok = (
                    abs(curr_cam_l - target_cam) <= cam_tol
                    and abs(curr_cam_r - target_cam) <= cam_tol
                    and not cam_illegal
                )
                disp_cam, act_cam = (
                    (curr_cam_raw, "Listo")
                    if cam_ok
                    else resolve_pair_display_and_action(
                        raw_setup, curr_cam_raw, curr_cam_l, cam_siblings, target_cam, target_cam_str, cam_tol, cam_unit, 1
                    )
                )
                checklist.append({
                    "id": cam_id,
                    "category": "Suspensión y Chasis",
                    "garage_location_es": format_location_es(cam_path, f"CHASIS › {cam_hint}", len(cam_siblings) > 0),
                    "parameter_es": cam_label_es,
                    "current_value": disp_cam,
                    "recommended_value": target_cam_str,
                    "action_es": act_cam,
                    "mock_apply_value": target_cam_str,
                    "setup_path": cam_path,
                    "secondary_setup_paths": cam_siblings,
                    "status": "matched" if cam_ok else "adjust",
                    "priority": "critical" if cam_illegal and not cam_ok else ("high" if cam_asym and not cam_ok else ("medium" if not cam_ok else "ok")),
                    "reason_es": (
                        f"Evita fallo de Inspeccion Tecnica por ganancia cinematica de caida al mover alturas o gasolina "
                        f"(limite legal {min_legal_cam:.1f}°; igualamos ambos lados)."
                        if min_legal_cam is not None
                        else "Iguala los angulos de caida izquierda y derecha para comportamiento simetrico."
                    ),
                })

        # --- 8C. Aleron Trasero (soporta "10.7 grados", "17°", "11.5 deg", "-6.00 deg" y entero) ---
        if not is_fixed and car.has_aero:
            wing_candidates = ("RearWingAngle", "RearWingSetting", "WingSetting", "WingAngle", "RearWingPosition", "RearWing", "Wing_Angle")
            wing_path, wing_curr = find_garage_key(
                raw_setup,
                wing_candidates,
                "Rear",
            )
            if wing_path is None:
                wing_path, wing_curr = find_garage_key(
                    raw_setup,
                    wing_candidates,
                )
            if wing_path is not None or not has_real_setup:
                base_w_raw = str(get_value_at_path(base_setup, wing_path) or wing_curr or "4 deg")
                curr_w_raw = str(wing_curr or base_w_raw)
                has_deg_symbol = "°" in curr_w_raw
                has_grados_word = "grado" in curr_w_raw.lower()
                has_deg_word = "deg" in curr_w_raw.lower()
                dec_match = re.search(r"\.(\d+)", curr_w_raw)
                dec_places = len(dec_match.group(1)) if dec_match else 0

                base_w = parse_float_from_unit(base_w_raw, 4.0)
                curr_w = parse_float_from_unit(curr_w_raw, base_w)
                key_low_w = wing_path[-1].lower() if wing_path else ""

                if key_low_w == "rearwingposition":
                    target_w = base_w if (preserve_chassis and not is_wet) else float(2 if (eff_safe or is_wet) else 1)
                elif is_oval:
                    # En Superspeedway / IndyCar (ej. -6.00 deg): Safe suma +0.50 deg de apoyo, Esports resta -0.50 deg para velocidad punta
                    w_delta = (0.5 if eff_safe else (-0.5 if eff_esports else 0.0)) + (-0.5 if "slow_straights" in symptoms else 0.0)
                    target_w = round(base_w + w_delta, max(1, dec_places))
                else:
                    if has_real_setup and (is_live_iracing or preserve_chassis):
                        w_delta = 0.0
                    elif has_real_setup and snapshot.get("loaded_setup_name", "") not in ("baseline_26c.sto", "baseline.sto"):
                        w_delta = 0.0
                    else:
                        df_map = {"ultra_low": -3.0, "low": -1.0, "medium": 1.0, "high": 3.0}
                        w_delta = df_map.get(track.downforce_level, 0.0)

                    if eff_safe:
                        w_delta += 1.0
                    elif eff_esports and track.downforce_level != "ultra_low":
                        w_delta -= 2.0 if track.downforce_level in ("medium", "high") else 1.0
                    elif eff_esports and track.downforce_level == "ultra_low":
                        w_delta -= 1.0
                    if track.altitude_m >= 600 and not is_live_iracing and not has_real_setup:
                        w_delta += 1.0
                    if is_wet:
                        w_delta += 3.0
                    if "slow_straights" in symptoms:
                        w_delta -= 1.0
                    if "entry_oversteer" in symptoms or "exit_oversteer" in symptoms:
                        w_delta += 1.0

                    min_w = -10.0 if base_w < 0 else (1.0 if (dec_places == 0 and base_w >= 1.0 and not has_deg_symbol and not has_deg_word) else 0.0)
                    max_w = max(22.0, base_w + 4.0) if has_real_setup else 12.0
                    target_w = max(min_w, min(max_w, round(base_w + w_delta, max(1, dec_places) if dec_places > 0 else 0)))

                wing_ok = abs(curr_w - target_w) <= (0.20 if dec_places >= 2 else 0.35)

                if has_deg_symbol:
                    target_w_str = f"{target_w:.{dec_places}f}°" if dec_places > 0 else f"{int(round(target_w))}°"
                    w_unit_lbl = "°"
                elif has_grados_word:
                    target_w_str = f"{target_w:.{dec_places}f} grados" if dec_places > 0 else f"{int(round(target_w))} grados"
                    w_unit_lbl = " grados"
                elif has_deg_word:
                    target_w_str = f"{target_w:.{dec_places}f} deg" if dec_places > 0 else f"{int(round(target_w))} deg"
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
                    "action_es": "Listo" if wing_ok else build_numeric_action_label(curr_w, target_w, w_unit_lbl, dec_places),
                    "mock_apply_value": target_w_str,
                    "setup_path": wing_path or ["TiresAero", "AeroSettings", "RearWingSetting"],
                    "status": "matched" if wing_ok else "adjust",
                    "priority": "high" if abs(curr_w - target_w) >= 2.0 else ("medium" if not wing_ok else "ok"),
                    "reason_es": "Mas carga planta la cola en curva rapida (Safe); menos aleron gana velocidad punta en recta (Esports).",
                })

        if any_tech_failure:
            alerts.insert(
                0,
                {
                    "severity": "tech_error",
                    "title": "Inspeccion tecnica fallida o altura ilegal en garaje",
                    "detail": " ".join(tech_failures_es),
                },
            )
        elif fuel_sag_compensated:
            alerts.append({
                "severity": "tech_guard",
                "title": "Proteccion automatica de Inspeccion Tecnica activa",
                "detail": (
                    "Al subir la carga de combustible compensamos el asiento del muelle / altura "
                    "para evitar que el peso extra baje el chasis a 'Demasiado bajo'."
                ),
            })

        # ------------------------------------------------------------------
        # 9. Item de Garaje: Nivel de Combustible
        # ------------------------------------------------------------------
        if not is_fixed and (fuel_path is not None or not has_real_setup):
            curr_fuel_raw = str(fuel_curr or f"{float(telemetry.get('fuel_level_liters') or 30.0):.1f} L")
            is_gal = "gal" in curr_fuel_raw.lower()
            curr_f_val_l = volume_to_liters(curr_fuel_raw)
            fuel_tol_l = max(1.0, min(2.2, est_fpl * 0.32))
            fuel_matched = abs(curr_f_val_l - rec_start_l) <= fuel_tol_l

            if is_gal:
                curr_disp = round(curr_f_val_l / 3.78541, 1)
                targ_disp = round(rec_start_l / 3.78541, 1)
                rec_fuel_str = f"{targ_disp:.1f} gal"
                fuel_action = "Listo" if fuel_matched else build_numeric_action_label(curr_disp, targ_disp, " gal", 1)
            else:
                rec_fuel_str = f"{rec_start_l:.1f} L"
                fuel_action = "Listo" if fuel_matched else build_numeric_action_label(curr_f_val_l, rec_start_l, " L", 1)

            bop_note = f" [Tope BoP {int(round(max_fuel_pct * 100))}%]" if bop_limited else ""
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
                "priority": "critical" if curr_f_val_l < (rec_start_l - est_fpl) and not needs_pit_stop else ("medium" if not fuel_matched else "ok"),
                "reason_es": (
                    f"{race_source_es} en {track.length_km:.2f} km (~{lap_time_s:.1f}s/vta por {lap_source_es}, "
                    f"{'consumo real IBT' if measured_fpl > 0.12 else 'consumo est.'} {est_fpl:.2f} L/vta){bop_note}."
                ),
            })

        # ------------------------------------------------------------------
        # 10. Puntaje de Comodidad y Verificacion Final de Inspeccion Tecnica
        # ------------------------------------------------------------------
        total_items = len(checklist)
        matched_items = sum(1 for item in checklist if item["status"] == "matched")
        penalty = sum(
            22 if i["priority"] == "critical" else (11 if i["priority"] == "high" else (6 if i["priority"] == "medium" else 4))
            for i in checklist
            if i["status"] != "matched"
        )
        comfort_score = max(18, min(100, 100 - penalty)) if total_items > 0 else 100
        if matched_items == total_items and total_items > 0 and not any_tech_failure:
            comfort_score = 100
        if any_tech_failure:
            comfort_score = min(comfort_score, 42)

        if is_oval:
            tire_targets = {
                "is_oval": True,
                "min_cold_kpa": car.min_cold_kpa,
                "target_hot_min_kpa": car.oval_target_hot_left_kpa[0],
                "target_hot_max_kpa": car.oval_target_hot_right_kpa[1],
                "target_hot_min_psi": kpa_to_psi(car.oval_target_hot_left_kpa[0]),
                "target_hot_max_psi": kpa_to_psi(car.oval_target_hot_right_kpa[1]),
                "oval_left_hot_kpa": list(car.oval_target_hot_left_kpa),
                "oval_right_hot_kpa": list(car.oval_target_hot_right_kpa),
            }
        else:
            tire_targets = {
                "is_oval": False,
                "min_cold_kpa": car.min_cold_kpa,
                "target_hot_min_kpa": car.target_hot_kpa_min,
                "target_hot_max_kpa": car.target_hot_kpa_max,
                "target_hot_min_psi": kpa_to_psi(car.target_hot_kpa_min),
                "target_hot_max_psi": kpa_to_psi(car.target_hot_kpa_max),
            }

        return {
            "recommended_base_sto": recommended_base_sto,
            "tech_inspection_passed": not any_tech_failure,
            "tech_failures_es": tech_failures_es,
            "comfort_score": comfort_score,
            "matched_count": matched_items,
            "total_count": total_items,
            "alerts": alerts,
            "fuel_plan": {
                "estimated_lap_time_s": lap_time_s,
                "lap_time_source_es": lap_source_es,
                "race_source_es": race_source_es,
                "track_length_km": round(track.length_km, 3),
                "fuel_per_lap_liters": est_fpl,
                "estimated_laps": race_laps,
                "total_fuel_needed_liters": target_fuel_l,
                "recommended_start_liters": rec_start_l,
                "tank_capacity_liters": raw_tank_l,
                "effective_tank_liters": effective_tank_l,
                "max_fuel_pct": round(max_fuel_pct, 4),
                "bop_limited": bop_limited,
                "needs_pit_stop": needs_pit_stop,
            },
            "tire_targets": tire_targets,
            "checklist": checklist,
            "driver_tips_es": self._build_driving_tips(car, track, track_temp, is_wet, is_oval, comfort),
        }

    @staticmethod
    def _build_driving_tips(
        car: CarProfile,
        track: TrackProfile,
        track_temp: float,
        is_wet: bool,
        is_oval: bool,
        comfort: DriverComfortProfile,
    ) -> List[str]:
        tips = list(car.quirks_es[:2])
        if track.notes_es:
            tips.append(f"Pista: {track.notes_es}")
        if is_oval:
            tips.append(
                "En Ovalo cuida el neumatico delantero derecho (RF): si entras pasado y arrastras la direccion, "
                "sobrecalentaras la banda interna y perderas giro a mitad de tanda."
            )
        elif is_wet:
            tips.append("En lluvia frena fuera de la linea negra engomada y evita tocar pianos pintados al acelerar.")
        elif track_temp >= 38.0:
            tips.append("Con asfalto caliente no gires el volante de mas: arrastrar el frente dispara la temperatura superficial.")
        if comfort.balance_style == "safe":
            tips.append("Modo SEGURO activo: tren trasero plantado, frenada estable, alturas con margen legal y reserva extra de combustible.")
        elif comfort.balance_style in ("esports", "agile"):
            tips.append(
                "Modo ESPORTS activo: rake agresivo, menos aleron/TC, amortiguadores y convergencia de rotacion rapida y minimo peso de gasolina."
            )
        return tips
