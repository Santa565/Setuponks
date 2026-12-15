"""
Base de conocimiento técnico de carros y pistas de iRacing para Setuponks.
Combina perfiles específicos calibrados para Road (Rookie/D, GT4, GT3, Fórmula, GTP)
con inferencia dinámica universal para cualquier carro o pista del simulador.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class CarProfile:
    car_id: str
    name: str
    category: str  # "Rookie/D", "GT4", "GT3", "Formula", "Prototype", "Dynamic"
    layout: str  # "front_engine_rwd", "mid_engine_rwd", "rear_engine_rwd", "awd", "fwd"
    has_aero: bool
    has_abs: bool
    has_tc: bool
    has_wet_tire_compound: bool  # False cuando usa llanta rayada multi-clima (MX-5, FF1600, GR86)
    min_cold_kpa: float
    optimal_cold_26c_kpa: float  # Presión en frío base a 26°C de pista (LF, RF, LR, RR promedio)
    target_hot_kpa_min: float
    target_hot_kpa_max: float
    wet_cold_kpa: float
    base_brake_bias: float  # % delantero base equilibrado
    brake_bias_step: float
    fuel_per_km_liters: float  # Consumo medio por km de pista
    tank_capacity_liters: float
    baseline_sto_dry: Dict[str, str] = field(default_factory=dict)  # low/medium/high downforce .sto sugerido
    baseline_sto_wet: str = "wet.sto (o baseline + ajustes lluvia)"
    quirks_es: List[str] = field(default_factory=list)
    front_bias_offset_kpa: float = 0.0  # Algunos carros delanteros pesados usan distinto frío delante/detrás


@dataclass
class TrackProfile:
    track_id: str
    name: str
    length_km: float
    downforce_level: str  # "ultra_low", "low", "medium", "high"
    kerb_severity: str  # "smooth", "moderate", "aggressive"
    bumpiness: str  # "smooth", "moderate", "bumpy"
    braking_severity: str  # "light", "medium", "heavy"
    loaded_side: str  # "balanced", "left_heavy", "right_heavy"  (ej. Watkins Glen carga lado izquierdo en curvas a derechas)
    altitude_m: int = 150
    notes_es: str = ""


CAR_PROFILES: Dict[str, CarProfile] = {
    "mx5 mx52016": CarProfile(
        car_id="mx5 mx52016",
        name="Global Mazda MX-5 Cup",
        category="Rookie/D",
        layout="front_engine_rwd",
        has_aero=False,
        has_abs=True,
        has_tc=False,
        has_wet_tire_compound=False,
        min_cold_kpa=172.0,
        optimal_cold_26c_kpa=176.0,
        target_hot_kpa_min=195.0,
        target_hot_kpa_max=204.0,
        wet_cold_kpa=184.0,
        base_brake_bias=57.0,
        brake_bias_step=0.5,
        fuel_per_km_liters=0.42,
        tank_capacity_liters=45.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "advanced.sto (o baseline.sto)",
            "high": "advanced.sto",
        },
        baseline_sto_wet="baseline.sto (+ ARB desconectada atrás)",
        quirks_es=[
            "Sin carga aerodinámica: todo el agarre depende del balance mecánico (alturas/rake y barras ARB).",
            "Mantener inercia en curva es vital; un exceso de sobreviraje frena mucho al derrapar sin potencia para recuperar.",
            "Usa neumático multi-clima: en lluvia sube presiones y desconecta/ablanda la barra trasera.",
        ],
    ),
    "bmwm2csr": CarProfile(
        car_id="bmwm2csr",
        name="BMW M2 CS Racing",
        category="Rookie/D",
        layout="front_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=158.0,
        optimal_cold_26c_kpa=166.0,
        target_hot_kpa_min=190.0,
        target_hot_kpa_max=200.0,
        wet_cold_kpa=186.0,
        base_brake_bias=58.0,
        brake_bias_step=0.4,
        fuel_per_km_liters=0.62,
        tank_capacity_liters=85.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "high_downforce.sto (o baseline.sto)",
        },
        quirks_es=[
            "Chasis pesado (1550 kg) con motor delantero turbo: castiga mucho los neumáticos delanteros si entras pasado.",
            "Frena un poco antes para cuidar las gomas delanteras y aprovecha el torque temprano a la salida.",
            "El modo MDM/TC ayuda en salidas lentas, pero en pista caliente cuida la presión delantera.",
        ],
        front_bias_offset_kpa=-2.0,
    ),
    "raygr22": CarProfile(
        car_id="raygr22",
        name="Ray FF1600",
        category="Formula",
        layout="mid_engine_rwd",
        has_aero=False,
        has_abs=False,
        has_tc=False,
        has_wet_tire_compound=False,
        min_cold_kpa=138.0,
        optimal_cold_26c_kpa=143.0,
        target_hot_kpa_min=158.0,
        target_hot_kpa_max=167.0,
        wet_cold_kpa=155.0,
        base_brake_bias=56.8,
        brake_bias_step=0.4,
        fuel_per_km_liters=0.28,
        tank_capacity_liters=26.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "baseline.sto",
        },
        baseline_sto_wet="wet.sto (misma llanta rayada, suspensión blanda)",
        quirks_es=[
            "Monoplaza sin alerones, sin ABS y sin TC: la transferencia de pesos con el freno controla toda la rotación.",
            "Muy sensible al Brake Bias: si bloqueas atrás trompeas al instante; en frío adelanta +0.8% el reparto de frenada.",
            "Neumático rayado multi-clima para seco y mojado.",
        ],
    ),
    "toyotagr86": CarProfile(
        car_id="toyotagr86",
        name="Toyota GR86",
        category="Rookie/D",
        layout="front_engine_rwd",
        has_aero=False,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=False,
        min_cold_kpa=172.0,
        optimal_cold_26c_kpa=175.0,
        target_hot_kpa_min=194.0,
        target_hot_kpa_max=202.0,
        wet_cold_kpa=184.0,
        base_brake_bias=57.5,
        brake_bias_step=0.5,
        fuel_per_km_liters=0.48,
        tank_capacity_liters=50.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "baseline.sto",
        },
        quirks_es=[
            "Suspensión más blanda que un GT4; absorbe muy bien los pianos pero requiere suavidad al soltar el freno.",
        ],
    ),
    "bmwm4evogt4": CarProfile(
        car_id="bmwm4evogt4",
        name="BMW M4 G82 GT4 Evo",
        category="GT4",
        layout="front_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=155.0,
        optimal_cold_26c_kpa=162.0,
        target_hot_kpa_min=184.0,
        target_hot_kpa_max=193.0,
        wet_cold_kpa=184.0,
        base_brake_bias=57.8,
        brake_bias_step=0.3,
        fuel_per_km_liters=0.66,
        tank_capacity_liters=100.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        quirks_es=[
            "Gran estabilidad sobre pianos altos, pero tiende al subviraje en horquillas lentas si la barra delantera va dura.",
            "El torque del motor turbo exige buen control o +1 click de TC en asfalto mayor a 38°C.",
        ],
        front_bias_offset_kpa=-1.5,
    ),
    "porsche718gt4": CarProfile(
        car_id="porsche718gt4",
        name="Porsche 718 Cayman GT4 Clubsport MR",
        category="GT4",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=155.0,
        optimal_cold_26c_kpa=162.0,
        target_hot_kpa_min=184.0,
        target_hot_kpa_max=193.0,
        wet_cold_kpa=184.0,
        base_brake_bias=54.5,
        brake_bias_step=0.3,
        fuel_per_km_liters=0.63,
        tank_capacity_liters=95.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        quirks_es=[
            "Motor central muy ágil en cambios de dirección; cuida la altura en pianos tipo salchicha para no rebotar.",
        ],
    ),
    "ferrari296gt3": CarProfile(
        car_id="ferrari296gt3",
        name="Ferrari 296 GT3",
        category="GT3",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=157.0,
        target_hot_kpa_min=176.0,
        target_hot_kpa_max=185.0,
        wet_cold_kpa=186.0,
        base_brake_bias=53.6,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.76,
        tank_capacity_liters=104.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Aerodinámica muy sensible a la altura trasera (rake): subir +2 mm atrás da mucha rotación rápida, bajarlo clava la cola.",
            "Excelente entrada de curva; si sientes nerviosismo en curvas rápidas, sube +1 punto de alerón o baja 1-2 mm la altura trasera.",
        ],
    ),
    "porsche992gt3r": CarProfile(
        car_id="porsche992gt3r",
        name="Porsche 911 GT3 R (992)",
        category="GT3",
        layout="rear_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=156.0,
        target_hot_kpa_min=176.0,
        target_hot_kpa_max=185.0,
        wet_cold_kpa=186.0,
        base_brake_bias=50.6,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.74,
        tank_capacity_liters=99.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Motor colgado atrás: tracción brutal saliendo de curvas lentas, pero el frente se vuelve ligero cuando baja el tanque de gasolina.",
            "Requiere trail-braking suave hasta el vértice para mantener peso en el eje delantero y evitar subviraje al dar gas.",
        ],
        front_bias_offset_kpa=1.5,
    ),
    "bmwm4gt3": CarProfile(
        car_id="bmwm4gt3",
        name="BMW M4 GT3",
        category="GT3",
        layout="front_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=157.0,
        target_hot_kpa_min=176.0,
        target_hot_kpa_max=185.0,
        wet_cold_kpa=186.0,
        base_brake_bias=54.6,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.77,
        tank_capacity_liters=110.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Distancia entre ejes larga: se traga los pianos y baches como ningún otro GT3 (ideal para Sebring, Monza o Nürburgring).",
            "Para que gire mejor en curvas cerradas, suele agradecer menos precarga de diferencial y barra delantera un punto más blanda.",
        ],
        front_bias_offset_kpa=-1.0,
    ),
    "chevyvettez06rgt3": CarProfile(
        car_id="chevyvettez06rgt3",
        name="Chevrolet Corvette Z06 GT3.R",
        category="GT3",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=157.0,
        target_hot_kpa_min=176.0,
        target_hot_kpa_max=185.0,
        wet_cold_kpa=186.0,
        base_brake_bias=53.2,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.76,
        tank_capacity_liters=105.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "V8 central muy reactivo; mantener plataforma aerodinámica estable en frenada evita latigazos al soltar el pedal.",
        ],
    ),
    "dallaraf4": CarProfile(
        car_id="dallaraf4",
        name="FIA F4",
        category="Formula",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=False,
        has_tc=False,
        has_wet_tire_compound=True,
        min_cold_kpa=138.0,
        optimal_cold_26c_kpa=144.0,
        target_hot_kpa_min=160.0,
        target_hot_kpa_max=170.0,
        wet_cold_kpa=165.0,
        base_brake_bias=56.5,
        brake_bias_step=0.25,
        fuel_per_km_liters=0.41,
        tank_capacity_liters=42.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Sin ABS: la presión máxima de freno y el Brake Bias deben ajustarse a la temperatura del asfalto para evitar planos.",
            "Equilibrio mixto entre alerones y agarre mecánico en curvas lentas.",
        ],
    ),
    "cadillacvseriesrgtp": CarProfile(
        car_id="cadillacvseriesrgtp",
        name="Cadillac V-Series.R GTP",
        category="Prototype",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=False,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=156.0,
        target_hot_kpa_min=175.0,
        target_hot_kpa_max=186.0,
        wet_cold_kpa=186.0,
        base_brake_bias=53.0,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.72,
        tank_capacity_liters=90.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Prototipo LMDh sin ABS: neumáticos fríos en las primeras 2 vueltas bloquean facilísimo; usa Brake Migration progresivo.",
            "Altísima dependencia del efecto suelo: tocar fondo (bottoming) rompe el agarre aerodinámico de golpe.",
        ],
    ),
    "porsche991rsr": CarProfile(
        car_id="porsche991rsr",
        name="Porsche 911 RSR (GTE)",
        category="GTE",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=False,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=165.0,
        optimal_cold_26c_kpa=172.0,
        target_hot_kpa_min=180.0,
        target_hot_kpa_max=189.0,
        wet_cold_kpa=188.0,
        base_brake_bias=56.4,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.525,
        tank_capacity_liters=99.0,
        baseline_sto_dry={
            "ultra_low": "lemans_low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "GTE SIN ABS: si el asfalto está frío (<21 °C) y llevas el Brake Bias muy atrás, bloquearás el eje trasero y trompearás en frenada fuerte.",
            "Depende mucho del difusor trasero: evita que la altura trasera toque el suelo a alta velocidad.",
        ],
    ),
    "porsche9922cup": CarProfile(
        car_id="porsche9922cup",
        name="Porsche 911 Cup (992.2)",
        category="Cup",
        layout="rear_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=162.0,
        target_hot_kpa_min=174.0,
        target_hot_kpa_max=183.0,
        wet_cold_kpa=182.0,
        base_brake_bias=50.5,
        brake_bias_step=0.25,
        fuel_per_km_liters=0.52,
        tank_capacity_liters=110.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Motor trasero (38.7% peso adelante): frena recto antes de meter el volante y usa trail-braking suave para cargar el eje delantero.",
            "Muy sensible a las barras estabilizadoras y al ángulo de alerón; en Nordschleife evita alturas demasiado bajas para no tocar fondo en compresiones.",
        ],
        front_bias_offset_kpa=0.0,
    ),
}


TRACK_PROFILES: Dict[str, TrackProfile] = {
    "spa": TrackProfile(
        track_id="spa",
        name="Circuit de Spa-Francorchamps",
        length_km=7.004,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="smooth",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=420,
        notes_es="Compromiso clásico entre velocidad punta en Kemmel Straight y apoyo en Pouhon/Blanchimont.",
    ),
    "monza": TrackProfile(
        track_id="monza",
        name="Autodromo Nazionale Monza",
        length_km=5.793,
        downforce_level="ultra_low",
        kerb_severity="aggressive",
        bumpiness="smooth",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=162,
        notes_es="Mínimo drag en recta, frenada ultra estable para T1 y suspensión capaz de tragarse las salchichas de Roggia/Ascari.",
    ),
    "watkinsglen": TrackProfile(
        track_id="watkinsglen",
        name="Watkins Glen International (Boot)",
        length_km=5.472,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="smooth",
        braking_severity="medium",
        loaded_side="left_heavy",
        altitude_m=460,
        notes_es="Curvas rápidas enlazadas (Esses y Outer Loop) que sobrecalientan el lado izquierdo (LF y LR).",
    ),
    "sebring": TrackProfile(
        track_id="sebring",
        name="Sebring International Raceway",
        length_km=6.019,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="bumpy",
        braking_severity="heavy",
        loaded_side="balanced",
        altitude_m=20,
        notes_es="Losas de concreto extremadamente bacheadas en Sunset Bend y T1: requiere amortiguación absorbente y +2 mm de altura.",
    ),
    "lagunaseca": TrackProfile(
        track_id="lagunaseca",
        name="WeatherTech Raceway Laguna Seca",
        length_km=3.602,
        downforce_level="high",
        kerb_severity="aggressive",
        bumpiness="moderate",
        braking_severity="heavy",
        loaded_side="right_heavy",
        altitude_m=250,
        notes_es="Asfalto de poco agarre cuando calienta y fuertes cambios de rasante (Sacacorchos). Prioriza tracción y carga aero.",
    ),
    "roadatlanta": TrackProfile(
        track_id="roadatlanta",
        name="Michelin Raceway Road Atlanta",
        length_km=4.088,
        downforce_level="medium",
        kerb_severity="aggressive",
        bumpiness="moderate",
        braking_severity="heavy",
        loaded_side="right_heavy",
        altitude_m=320,
        notes_es="Esses rápidos en bajada + recta larga hacia T10a. Requiere atacar pianos altos en T3 y T5 sin desestabilizarse.",
    ),
    "daytona": TrackProfile(
        track_id="daytona",
        name="Daytona International Speedway (Road)",
        length_km=5.729,
        downforce_level="ultra_low",
        kerb_severity="moderate",
        bumpiness="smooth",
        braking_severity="heavy",
        loaded_side="right_heavy",
        altitude_m=5,
        notes_es="Velocidad punta en el peralte es prioritaria, cuidando que el carro no toque fondo por compresión en el banking y frenada al Bus Stop.",
    ),
    "suzuka": TrackProfile(
        track_id="suzuka",
        name="Suzuka International Racing Course",
        length_km=5.807,
        downforce_level="high",
        kerb_severity="moderate",
        bumpiness="smooth",
        braking_severity="medium",
        loaded_side="balanced",
        altitude_m=60,
        notes_es="Primer sector de S enlazadas exige un frente preciso y ágil en cambios de apoyo rápidos.",
    ),
    "interlagos": TrackProfile(
        track_id="interlagos",
        name="Autódromo José Carlos Pace (Interlagos)",
        length_km=4.309,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="moderate",
        braking_severity="medium",
        loaded_side="right_heavy",
        altitude_m=765,
        notes_es="Altitud elevada (765 m): el aire menos denso reduce ~8% la carga aerodinámica real frente al nivel del mar.",
    ),
    "okayama": TrackProfile(
        track_id="okayama",
        name="Okayama International Circuit",
        length_km=3.703,
        downforce_level="high",
        kerb_severity="moderate",
        bumpiness="smooth",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=240,
        notes_es="Horquillas muy lentas seguidas de rectas: la tracción mecánica trasera marca toda la diferencia.",
    ),
    "nurburgring": TrackProfile(
        track_id="nurburgring",
        name="Nürburgring Grand-Prix-Strecke",
        length_km=5.148,
        downforce_level="high",
        kerb_severity="aggressive",
        bumpiness="moderate",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=620,
        notes_es="Clima fresco frecuente en Eifel y chicane NGK con pianos altos; necesita buena absorción y rotación en curvas medias.",
    ),
    "nurburgring_combined": TrackProfile(
        track_id="nurburgring_combined",
        name="Nürburgring Combined (Gesamtstrecke 24h)",
        length_km=25.378,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="bumpy",
        braking_severity="heavy",
        loaded_side="balanced",
        altitude_m=620,
        notes_es="Trazado muy largo y bacheado con saltos y compresiones: prioridad a suspensión absorbente, estabilidad en alta velocidad y cálculo preciso de combustible.",
    ),
    "lemans": TrackProfile(
        track_id="lemans",
        name="Circuit des 24 Heures du Mans",
        length_km=13.626,
        downforce_level="ultra_low",
        kerb_severity="moderate",
        bumpiness="bumpy",
        braking_severity="heavy",
        loaded_side="balanced",
        altitude_m=65,
        notes_es="Rectas larguísimas (Mulsanne) que enfrían los neumáticos y frenadas violentas hacia chicanas: requiere bajo alerón pero mucha estabilidad de frenada para no bloquear en frío.",
    ),
}


def resolve_car_profile(
    car_path: str,
    car_screen_name: str = "",
    raw_car_setup: Optional[Dict[str, Any]] = None,
) -> CarProfile:
    """
    Busca el perfil exacto del carro o construye dinámicamente uno adaptado
    inspeccionando el nombre y la estructura real de `CarSetup` del SDK de iRacing.
    """
    norm_path = (car_path or "").strip().lower()
    norm_name = (car_screen_name or "").strip().lower()

    if norm_path in CAR_PROFILES:
        return CAR_PROFILES[norm_path]

    # Búsqueda flexible por alias / subcadena
    aliases = {
        "mx5": "mx5 mx52016",
        "m2cs": "bmwm2csr",
        "bmwm2": "bmwm2csr",
        "ray": "raygr22",
        "ff1600": "raygr22",
        "gr86": "toyotagr86",
        "m4gt4": "bmwm4evogt4",
        "m4evogt4": "bmwm4evogt4",
        "718": "porsche718gt4",
        "cayman": "porsche718gt4",
        "296": "ferrari296gt3",
        "992gt3": "porsche992gt3r",
        "911gt3r": "porsche992gt3r",
        "m4gt3": "bmwm4gt3",
        "z06": "chevyvettez06rgt3",
        "vette": "chevyvettez06rgt3",
        "f4": "dallaraf4",
        "fiaf4": "dallaraf4",
        "cadillacvseries": "cadillacvseriesrgtp",
        "991rsr": "porsche991rsr",
        "rsr": "porsche991rsr",
        "9922cup": "porsche9922cup",
        "992cup": "porsche9922cup",
        "911 cup": "porsche9922cup",
    }
    combined = f"{norm_path} {norm_name}"
    for key, target_id in aliases.items():
        if key in combined:
            return CAR_PROFILES[target_id]

    # Inferencia dinámica universal para cualquier otro GTE, GT3, GT4, GTP, Fórmula o Turismo
    setup_dump = str(raw_car_setup or {}).lower()
    is_gte = any(k in combined for k in ("gte", "c8r", "488gte", "m8gte", "fordgt"))
    is_gt3 = "gt3" in combined
    is_gt4 = "gt4" in combined
    is_gtp = any(k in combined for k in ("gtp", "lmdh", "lmp2", "arx06", "963"))
    is_formula = any(k in combined for k in ("formula", "dallara", "sfl", "f3", "indy", "ir04", "lotus"))

    has_aero = is_gt3 or is_gt4 or is_gtp or is_formula or ("wing" in setup_dump)
    has_abs = is_gt3 or is_gt4 or ("abs" in setup_dump)
    has_tc = is_gt3 or is_gt4 or is_gtp or ("tc" in setup_dump or "traction" in setup_dump)

    if is_gte:
        return CarProfile(
            car_id=norm_path or "dynamic_gte",
            name=car_screen_name or car_path or "GTE Detectado",
            category="GTE",
            layout="mid_engine_rwd",
            has_aero=True,
            has_abs=False,
            has_tc=True,
            has_wet_tire_compound=True,
            min_cold_kpa=165.0,
            optimal_cold_26c_kpa=172.0,
            target_hot_kpa_min=180.0,
            target_hot_kpa_max=189.0,
            wet_cold_kpa=188.0,
            base_brake_bias=56.0,
            brake_bias_step=0.2,
            fuel_per_km_liters=0.53,
            tank_capacity_liters=98.0,
            baseline_sto_dry={
                "ultra_low": "low_downforce.sto",
                "low": "low_downforce.sto",
                "medium": "medium_downforce.sto",
                "high": "high_downforce.sto",
            },
            baseline_sto_wet="wet.sto",
            quirks_es=["Vehículo GTE sin ABS: cuida no bloquear ruedas traseras en asfalto frío."],
        )

    if is_gt3:
        return CarProfile(
            car_id=norm_path or "dynamic_gt3",
            name=car_screen_name or car_path or "GT3 Detectado",
            category="GT3",
            layout="mid_engine_rwd",
            has_aero=True,
            has_abs=True,
            has_tc=True,
            has_wet_tire_compound=True,
            min_cold_kpa=152.0,
            optimal_cold_26c_kpa=157.0,
            target_hot_kpa_min=176.0,
            target_hot_kpa_max=185.0,
            wet_cold_kpa=186.0,
            base_brake_bias=53.5,
            brake_bias_step=0.2,
            fuel_per_km_liters=0.76,
            tank_capacity_liters=105.0,
            baseline_sto_dry={
                "ultra_low": "low_downforce_sprint.sto",
                "low": "low_downforce_sprint.sto",
                "medium": "medium_downforce_sprint.sto",
                "high": "high_downforce_sprint.sto",
            },
            baseline_sto_wet="wet.sto",
            quirks_es=["Perfil GT3 adaptado dinámicamente a partir de los parámetros reales de tu garaje."],
        )

    if is_gt4:
        return CarProfile(
            car_id=norm_path or "dynamic_gt4",
            name=car_screen_name or car_path or "GT4 Detectado",
            category="GT4",
            layout="front_engine_rwd",
            has_aero=True,
            has_abs=True,
            has_tc=True,
            has_wet_tire_compound=True,
            min_cold_kpa=155.0,
            optimal_cold_26c_kpa=162.0,
            target_hot_kpa_min=184.0,
            target_hot_kpa_max=193.0,
            wet_cold_kpa=184.0,
            base_brake_bias=56.5,
            brake_bias_step=0.3,
            fuel_per_km_liters=0.64,
            tank_capacity_liters=95.0,
            baseline_sto_dry={
                "ultra_low": "low_downforce.sto",
                "low": "low_downforce.sto",
                "medium": "medium_downforce.sto",
                "high": "high_downforce.sto",
            },
            quirks_es=["Perfil GT4 adaptado dinámicamente leyendo tu garaje actual."],
        )

    if is_formula or is_gtp:
        return CarProfile(
            car_id=norm_path or "dynamic_aero",
            name=car_screen_name or car_path or "Monoplaza / Prototipo",
            category="Prototype" if is_gtp else "Formula",
            layout="mid_engine_rwd",
            has_aero=has_aero,
            has_abs=has_abs,
            has_tc=has_tc,
            has_wet_tire_compound=True,
            min_cold_kpa=145.0 if is_formula else 152.0,
            optimal_cold_26c_kpa=150.0 if is_formula else 156.0,
            target_hot_kpa_min=166.0 if is_formula else 175.0,
            target_hot_kpa_max=176.0 if is_formula else 186.0,
            wet_cold_kpa=175.0,
            base_brake_bias=55.0,
            brake_bias_step=0.25,
            fuel_per_km_liters=0.50 if is_formula else 0.72,
            tank_capacity_liters=55.0 if is_formula else 90.0,
            baseline_sto_dry={
                "ultra_low": "low_downforce.sto",
                "low": "low_downforce.sto",
                "medium": "medium_downforce.sto",
                "high": "high_downforce.sto",
            },
            quirks_es=[
                "Alta sensibilidad aerodinámica y ausencia de ABS: calienta frenos y neumáticos gradualmente en la vuelta de salida."
            ],
        )

    return CarProfile(
        car_id=norm_path or "dynamic_car",
        name=car_screen_name or car_path or "Vehículo iRacing",
        category="Dynamic",
        layout="front_engine_rwd",
        has_aero=has_aero,
        has_abs=has_abs,
        has_tc=has_tc,
        has_wet_tire_compound=True,
        min_cold_kpa=155.0,
        optimal_cold_26c_kpa=165.0,
        target_hot_kpa_min=185.0,
        target_hot_kpa_max=196.0,
        wet_cold_kpa=185.0,
        base_brake_bias=56.0,
        brake_bias_step=0.3,
        fuel_per_km_liters=0.58,
        tank_capacity_liters=75.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "baseline.sto",
        },
        quirks_es=["Perfil dinámico generado en vivo leyendo la estructura CarSetup del garaje de iRacing."],
    )


def resolve_track_profile(
    track_name: str,
    track_display_name: str = "",
    track_length_km: float = 4.5,
    altitude_m: int = 150,
) -> TrackProfile:
    """
    Busca la pista en el catálogo calibrado o infiere sus demandas técnicas
    a partir de los metadatos `WeekendInfo` reportados por iRacing.
    """
    combined = f"{track_name} {track_display_name}".lower()

    keywords = {
        "combined": "nurburgring_combined",
        "gesamtstrecke": "nurburgring_combined",
        "nordschleife": "nurburgring_combined",
        "24h": "nurburgring_combined",
        "spa": "spa",
        "monza": "monza",
        "watkins": "watkinsglen",
        "glen": "watkinsglen",
        "sebring": "sebring",
        "laguna": "lagunaseca",
        "road atlanta": "roadatlanta",
        "roadatlanta": "roadatlanta",
        "daytona": "daytona",
        "suzuka": "suzuka",
        "interlagos": "interlagos",
        "jose carlos pace": "interlagos",
        "okayama": "okayama",
        "nurburgring": "nurburgring",
        "nürburgring": "nurburgring",
        "lemans": "lemans",
        "le mans": "lemans",
    }
    for kw, tid in keywords.items():
        if kw in combined:
            return TRACK_PROFILES[tid]

    # Inferencia dinámica por longitud y nombre
    downforce = "medium"
    if any(k in combined for k in ("le mans", "lemans", "bathurst", "talladega", "roval")):
        downforce = "low"
    elif track_length_km < 3.8 or any(k in combined for k in ("hungaroring", "zandvoort", "oulton", "brands")):
        downforce = "high"

    bumpiness = "bumpy" if any(k in combined for k in ("belle isle", "long beach", "chicago", "nordschleife")) else "moderate"

    return TrackProfile(
        track_id=track_name.lower().replace(" ", "_") or "dynamic_track",
        name=track_display_name or track_name or "Circuito Detectado",
        length_km=max(1.0, track_length_km),
        downforce_level=downforce,
        kerb_severity="moderate",
        bumpiness=bumpiness,
        braking_severity="medium",
        loaded_side="balanced",
        altitude_m=altitude_m,
        notes_es="Perfil inferido automáticamente desde los datos WeekendInfo de tu sesión de iRacing.",
    )
