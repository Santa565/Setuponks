"""
Base de conocimiento tecnico de carros y pistas de iRacing para Setuponks (v1.5.0).
Calibrado con manuales oficiales de iRacing y telemetrias reales `.ibt` para:
- Road / Formula / Prototipos (Rookie/D, Formula Vee, FF1600, F4, BMW M2 G87, GT4, Porsche Cup 992.2, GT3, GTE, LMP3, GTP)
- Ovalos y Superspeedways (NASCAR Cup Next Gen, Xfinity, Trucks, ARCA, Dallara IR18 IndyCar)
- Inferencia dinamica universal que lee las presiones base legales directamente de `CarSetup` para evitar valores fuera de rango.
"""

from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class CarProfile:
    car_id: str
    name: str
    category: str  # "Rookie/D", "GT4", "GT3", "Cup", "GTE", "Formula", "Prototype", "Oval", "Dynamic"
    layout: str  # "front_engine_rwd", "mid_engine_rwd", "rear_engine_rwd", "awd", "fwd"
    has_aero: bool
    has_abs: bool
    has_tc: bool
    has_wet_tire_compound: bool
    min_cold_kpa: float
    optimal_cold_26c_kpa: float
    target_hot_kpa_min: float
    target_hot_kpa_max: float
    wet_cold_kpa: float
    base_brake_bias: float
    brake_bias_step: float
    fuel_per_km_liters: float
    tank_capacity_liters: float
    baseline_sto_dry: Dict[str, str] = field(default_factory=dict)
    baseline_sto_wet: str = "wet.sto (o baseline + ajustes lluvia)"
    quirks_es: List[str] = field(default_factory=list)
    front_bias_offset_kpa: float = 0.0
    # Parametros fisicos de manuales oficiales y series iRacing (v1.5.0)
    min_front_rh_mm: float = 0.0
    min_rear_rh_mm: float = 0.0
    nordschleife_min_front_rh_mm: float = 0.0
    nordschleife_min_rear_rh_mm: float = 0.0
    perch_offset_lowers_rh: bool = True
    front_fuel_sag_mm_per_l: float = 0.022
    rear_fuel_sag_mm_per_l: float = 0.028
    arb_front_scale: Optional[List[str]] = None
    arb_rear_scale: Optional[List[str]] = None
    min_front_camber_deg: Optional[float] = None
    min_rear_camber_deg: Optional[float] = None
    min_brake_bias: float = 38.0
    max_brake_bias: float = 72.0
    default_series_minutes: int = 30
    is_oval_car: bool = False
    oval_left_cold_kpa: float = 138.0
    oval_right_cold_kpa: float = 276.0
    superspeedway_left_cold_kpa: float = 207.0
    superspeedway_right_cold_kpa: float = 345.0
    oval_target_hot_left_kpa: Tuple[float, float] = (148.0, 174.0)
    oval_target_hot_right_kpa: Tuple[float, float] = (295.0, 332.0)


@dataclass
class TrackProfile:
    track_id: str
    name: str
    length_km: float
    downforce_level: str  # "ultra_low", "low", "medium", "high"
    kerb_severity: str  # "smooth", "moderate", "aggressive"
    bumpiness: str  # "smooth", "moderate", "bumpy"
    braking_severity: str  # "light", "medium", "heavy"
    loaded_side: str  # "balanced", "left_heavy", "right_heavy"
    altitude_m: int = 150
    notes_es: str = ""
    is_oval: bool = False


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
        default_series_minutes=15,
        min_front_rh_mm=98.0,
        min_rear_rh_mm=102.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "advanced.sto (o baseline.sto)",
            "high": "advanced.sto",
        },
        baseline_sto_wet="baseline.sto (+ ARB desconectada atras)",
        quirks_es=[
            "Sin carga aerodinamica: todo el agarre depende del balance mecanico (alturas/rake y barras ARB).",
            "Mantener inercia en curva es vital; un exceso de sobreviraje frena mucho al derrapar sin potencia para recuperar.",
            "Usa neumatico multi-clima: en lluvia sube presiones y desconecta/ablanda la barra trasera.",
        ],
    ),
    "bmwm2g87": CarProfile(
        car_id="bmwm2g87",
        name="BMW M2 Racing (G87)",
        category="Rookie/D",
        layout="front_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=200.0,
        optimal_cold_26c_kpa=203.0,
        target_hot_kpa_min=216.0,
        target_hot_kpa_max=228.0,
        wet_cold_kpa=214.0,
        base_brake_bias=58.0,
        brake_bias_step=0.4,
        fuel_per_km_liters=0.58,
        tank_capacity_liters=90.0,
        default_series_minutes=20,
        min_front_rh_mm=108.0,
        min_rear_rh_mm=128.0,
        min_front_camber_deg=-3.6,
        min_rear_camber_deg=-2.7,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "baseline.sto",
        },
        quirks_es=[
            "Neumatico especifico G87 con presion minima legal de 200 kPa (29.0 psi).",
            "Chasis pesado con motor delantero turbo: frena recto y cuida la temperatura de las gomas delanteras.",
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
        fuel_per_km_liters=0.60,
        tank_capacity_liters=85.0,
        default_series_minutes=20,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "high_downforce.sto (o baseline.sto)",
        },
        quirks_es=[
            "Chasis pesado (1550 kg) con motor delantero turbo: castiga mucho los neumaticos delanteros si entras pasado.",
            "Frena un poco antes para cuidar las gomas delanteras y aprovecha el torque temprano a la salida.",
        ],
        front_bias_offset_kpa=-2.0,
    ),
    "formulavee": CarProfile(
        car_id="formulavee",
        name="Formula Vee",
        category="Formula",
        layout="mid_engine_rwd",
        has_aero=False,
        has_abs=False,
        has_tc=False,
        has_wet_tire_compound=False,
        min_cold_kpa=117.0,
        optimal_cold_26c_kpa=121.0,
        target_hot_kpa_min=124.0,
        target_hot_kpa_max=135.0,
        wet_cold_kpa=128.0,
        base_brake_bias=67.3,
        brake_bias_step=0.5,
        fuel_per_km_liters=0.20,
        tank_capacity_liters=20.0,
        front_bias_offset_kpa=-3.5,
        default_series_minutes=15,
        min_front_rh_mm=45.0,
        min_rear_rh_mm=115.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "baseline.sto",
        },
        quirks_es=[
            "Usa 117 kPa delante y 121 kPa atras de base (17.0 / 17.5 psi). Nunca bajes de 3ra marcha en curvas medias para no trompear por freno motor.",
            "Eje trasero oscilante sin diferencial autoblocante: manten siempre una pizca de gas para asentar la suspension trasera.",
        ],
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
        min_cold_kpa=124.0,
        optimal_cold_26c_kpa=128.0,
        target_hot_kpa_min=132.0,
        target_hot_kpa_max=144.0,
        wet_cold_kpa=138.0,
        base_brake_bias=56.0,
        brake_bias_step=0.4,
        fuel_per_km_liters=0.24,
        tank_capacity_liters=22.0,
        default_series_minutes=15,
        min_front_rh_mm=48.0,
        min_rear_rh_mm=48.0,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "baseline.sto",
        },
        baseline_sto_wet="wet.sto (misma llanta rayada, suspension blanda)",
        quirks_es=[
            "Monoplaza sin alerones, sin ABS y sin TC (minimo legal 124 kPa / 18.0 psi): la transferencia de pesos controla toda la rotacion.",
            "Muy sensible al Brake Bias: si bloqueas atras trompeas al instante; en frio adelanta +0.8% el reparto de frenada.",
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
        fuel_per_km_liters=0.46,
        tank_capacity_liters=50.0,
        default_series_minutes=15,
        baseline_sto_dry={
            "ultra_low": "baseline.sto",
            "low": "baseline.sto",
            "medium": "baseline.sto",
            "high": "baseline.sto",
        },
        quirks_es=[
            "Suspension mas blanda que un GT4; absorbe muy bien los pianos pero requiere suavidad al soltar el freno.",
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
        min_cold_kpa=172.0,
        optimal_cold_26c_kpa=176.0,
        target_hot_kpa_min=186.0,
        target_hot_kpa_max=196.0,
        wet_cold_kpa=190.0,
        base_brake_bias=57.8,
        brake_bias_step=0.3,
        fuel_per_km_liters=0.58,
        tank_capacity_liters=100.0,
        default_series_minutes=30,
        min_front_rh_mm=85.0,
        min_rear_rh_mm=85.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        quirks_es=[
            "Gran estabilidad sobre pianos altos, pero tiende al subviraje en horquillas lentas si la barra delantera va dura.",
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
        min_cold_kpa=172.0,
        optimal_cold_26c_kpa=176.0,
        target_hot_kpa_min=186.0,
        target_hot_kpa_max=197.0,
        wet_cold_kpa=190.0,
        base_brake_bias=51.5,
        brake_bias_step=0.3,
        fuel_per_km_liters=0.53,
        tank_capacity_liters=74.0,
        default_series_minutes=30,
        min_front_rh_mm=90.0,
        min_rear_rh_mm=88.0,
        min_front_camber_deg=-4.0,
        min_rear_camber_deg=-3.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        quirks_es=[
            "Motor central muy agil en cambios de direccion (presion fria base 176 kPa / 25.5 psi); cuida la altura en pianos altos.",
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
        target_hot_kpa_min=175.0,
        target_hot_kpa_max=185.0,
        wet_cold_kpa=186.0,
        base_brake_bias=53.6,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.66,
        tank_capacity_liters=104.0,
        default_series_minutes=40,
        min_front_rh_mm=50.0,
        min_rear_rh_mm=52.0,
        min_front_camber_deg=-4.0,
        min_rear_camber_deg=-3.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Aerodinamica muy sensible a la altura trasera (rake): mas altura atras da rotacion rapida, menos altura planta la cola.",
        ],
    ),
    "porsche992rgt3": CarProfile(
        car_id="porsche992rgt3",
        name="Porsche 911 GT3 R (992)",
        category="GT3",
        layout="rear_engine_rwd",
        has_aero=True,
        has_abs=True,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=159.0,
        target_hot_kpa_min=174.0,
        target_hot_kpa_max=184.0,
        wet_cold_kpa=186.0,
        base_brake_bias=50.0,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.64,
        tank_capacity_liters=100.0,
        default_series_minutes=40,
        min_front_rh_mm=50.0,
        min_rear_rh_mm=55.0,
        min_front_camber_deg=-4.0,
        min_rear_camber_deg=-3.0,
        front_fuel_sag_mm_per_l=0.036,
        rear_fuel_sag_mm_per_l=0.010,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Motor trasero y tanque adelante: traccion brutal saliendo de curvas lentas, pero el frente se aligera al gastar combustible.",
            "Requiere trail-braking suave hasta el vertice para cargar el eje delantero.",
        ],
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
        target_hot_kpa_min=175.0,
        target_hot_kpa_max=185.0,
        wet_cold_kpa=186.0,
        base_brake_bias=54.6,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.67,
        tank_capacity_liters=110.0,
        default_series_minutes=40,
        min_front_rh_mm=50.0,
        min_rear_rh_mm=52.0,
        min_front_camber_deg=-4.0,
        min_rear_camber_deg=-3.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Distancia entre ejes larga: absorbe pianos y baches con gran nobleza; agradece menos precarga de diferencial en curvas lentas.",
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
        target_hot_kpa_min=175.0,
        target_hot_kpa_max=185.0,
        wet_cold_kpa=186.0,
        base_brake_bias=53.2,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.66,
        tank_capacity_liters=105.0,
        default_series_minutes=40,
        min_front_rh_mm=50.0,
        min_rear_rh_mm=52.0,
        min_front_camber_deg=-4.0,
        min_rear_camber_deg=-3.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce_sprint.sto",
            "low": "low_downforce_sprint.sto",
            "medium": "medium_downforce_sprint.sto",
            "high": "high_downforce_sprint.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "V8 central muy reactivo; mantener plataforma aerodinamica estable en frenada evita latigazos al soltar el pedal.",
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
        fuel_per_km_liters=0.39,
        tank_capacity_liters=42.0,
        default_series_minutes=20,
        min_front_rh_mm=22.0,
        min_rear_rh_mm=28.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Sin ABS: el reparto de frenada debe ajustarse a la temperatura del asfalto para evitar bloqueos.",
        ],
    ),
    "ligierjsp320": CarProfile(
        car_id="ligierjsp320",
        name="Ligier JS P320 (LMP3)",
        category="Prototype",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=False,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=186.0,
        optimal_cold_26c_kpa=189.0,
        target_hot_kpa_min=198.0,
        target_hot_kpa_max=210.0,
        wet_cold_kpa=198.0,
        base_brake_bias=58.0,
        brake_bias_step=0.25,
        fuel_per_km_liters=0.58,
        tank_capacity_liters=100.0,
        default_series_minutes=30,
        min_front_rh_mm=40.0,
        min_rear_rh_mm=50.0,
        min_front_camber_deg=-3.5,
        min_rear_camber_deg=-3.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Prototipo LMP3 sin ABS con minimo legal de 186 kPa (27.0 psi): modula la presion del pedal al bajar velocidad.",
            "Volante a la derecha y gran par V8: usa el control de traccion y precarga del diferencial para traccionar limpio.",
        ],
    ),
    "porsche963gtp": CarProfile(
        car_id="porsche963gtp",
        name="Porsche 963 GTP",
        category="Prototype",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=False,
        has_tc=True,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=155.0,
        target_hot_kpa_min=175.0,
        target_hot_kpa_max=187.0,
        wet_cold_kpa=186.0,
        base_brake_bias=50.0,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.58,
        tank_capacity_liters=89.0,
        default_series_minutes=45,
        min_front_rh_mm=20.0,
        min_rear_rh_mm=25.0,
        min_front_camber_deg=-2.9,
        min_rear_camber_deg=-2.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Prototipo LMDh sin ABS (minimo 152 kPa): en las primeras 2 vueltas los neumaticos frios bloquean con facilidad.",
            "Usa barras estabilizadoras ArbAdj (1 blando a 15 rigido) y doble control de traccion TCLA (ganancia) / TCLO (deslizamiento).",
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
        optimal_cold_26c_kpa=155.0,
        target_hot_kpa_min=175.0,
        target_hot_kpa_max=186.0,
        wet_cold_kpa=186.0,
        base_brake_bias=52.0,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.59,
        tank_capacity_liters=89.0,
        default_series_minutes=45,
        min_front_rh_mm=20.0,
        min_rear_rh_mm=25.0,
        min_front_camber_deg=-2.9,
        min_rear_camber_deg=-2.0,
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Prototipo LMDh sin ABS: neumaticos frios en las primeras 2 vueltas bloquean muy facil; cuida la altura minima de 20 mm.",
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
        optimal_cold_26c_kpa=169.0,
        target_hot_kpa_min=180.0,
        target_hot_kpa_max=189.0,
        wet_cold_kpa=188.0,
        base_brake_bias=56.2,
        brake_bias_step=0.2,
        fuel_per_km_liters=0.53,
        tank_capacity_liters=99.0,
        default_series_minutes=45,
        min_front_rh_mm=50.0,
        min_rear_rh_mm=50.0,
        min_front_camber_deg=-4.5,
        min_rear_camber_deg=-3.5,
        baseline_sto_dry={
            "ultra_low": "lemans_low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "GTE SIN ABS: si el asfalto esta frio y llevas el Brake Bias muy atras, bloquearas el eje trasero en frenada fuerte.",
            "En series con restriccion BoP al 50% (ej. Le Mans Endurance), el garaje limita la carga maxima a 49.5 L.",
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
        min_cold_kpa=155.0,
        optimal_cold_26c_kpa=162.0,
        target_hot_kpa_min=174.0,
        target_hot_kpa_max=183.0,
        wet_cold_kpa=182.0,
        base_brake_bias=50.0,
        brake_bias_step=0.25,
        fuel_per_km_liters=0.525,
        tank_capacity_liters=110.0,
        default_series_minutes=30,
        min_front_rh_mm=72.0,
        min_rear_rh_mm=106.0,
        nordschleife_min_front_rh_mm=75.0,
        nordschleife_min_rear_rh_mm=108.2,
        min_front_camber_deg=-4.5,
        min_rear_camber_deg=-4.0,
        min_brake_bias=48.0,
        max_brake_bias=53.0,
        perch_offset_lowers_rh=True,
        front_fuel_sag_mm_per_l=0.040,
        rear_fuel_sag_mm_per_l=0.008,
        arb_front_scale=["1", "2", "3", "4", "7", "5", "6"],
        arb_rear_scale=["1", "2", "3", "4", "5", "7", "6"],
        baseline_sto_dry={
            "ultra_low": "low_downforce.sto",
            "low": "low_downforce.sto",
            "medium": "medium_downforce.sto",
            "high": "high_downforce.sto",
        },
        baseline_sto_wet="wet.sto",
        quirks_es=[
            "Manual oficial 992.2 Cup: valores negativos (-) en desviacion del asiento del muelle SUBEN la altura de marcha; positivos (+) la BAJAN.",
            "Escala real no lineal de barras estabilizadoras: Delantera 1-2-3-4-7-5-6 (6 es la mas rigida) y Trasera 1-2-3-4-5-7-6.",
        ],
    ),
    "stockcars toyotacamry2022": CarProfile(
        car_id="stockcars toyotacamry2022",
        name="NASCAR Cup Series Next Gen",
        category="Oval",
        layout="front_engine_rwd",
        has_aero=True,
        has_abs=False,
        has_tc=False,
        has_wet_tire_compound=True,
        min_cold_kpa=103.0,
        optimal_cold_26c_kpa=172.0,
        target_hot_kpa_min=195.0,
        target_hot_kpa_max=212.0,
        wet_cold_kpa=193.0,
        base_brake_bias=52.0,
        brake_bias_step=0.4,
        fuel_per_km_liters=0.51,
        tank_capacity_liters=75.7,
        default_series_minutes=50,
        perch_offset_lowers_rh=True,
        arb_front_scale=["P1", "P2", "P3", "P4", "P5"],
        arb_rear_scale=["P1", "P2", "P3", "P4", "P5"],
        is_oval_car=True,
        oval_left_cold_kpa=138.0,
        oval_right_cold_kpa=276.0,
        superspeedway_left_cold_kpa=207.0,
        superspeedway_right_cold_kpa=345.0,
        oval_target_hot_left_kpa=(148.0, 174.0),
        oval_target_hot_right_kpa=(295.0, 332.0),
        baseline_sto_dry={
            "ultra_low": "daytona_oval.sto / talladega.sto",
            "low": "charlotte_oval.sto",
            "medium": "charlotte_oval.sto",
            "high": "short_oval.sto",
        },
        quirks_es=[
            "En ovalo gira siempre a la izquierda: el lado derecho (RF/RR) lleva el doble de presion que el izquierdo (LF/LR) para soportar el peralte.",
            "El Peso Cruzado (Cross Weight / Wedge) controla el balance en ovalo: mas alto planta el coche (Safe), mas bajo libera la rotacion en el centro (Esports).",
        ],
    ),
    "dallarair18": CarProfile(
        car_id="dallarair18",
        name="Dallara IR18 IndyCar",
        category="Formula",
        layout="mid_engine_rwd",
        has_aero=True,
        has_abs=False,
        has_tc=False,
        has_wet_tire_compound=True,
        min_cold_kpa=152.0,
        optimal_cold_26c_kpa=159.0,
        target_hot_kpa_min=175.0,
        target_hot_kpa_max=188.0,
        wet_cold_kpa=179.0,
        base_brake_bias=57.5,
        brake_bias_step=0.3,
        fuel_per_km_liters=0.64,
        tank_capacity_liters=70.0,
        default_series_minutes=45,
        min_front_rh_mm=16.0,
        min_rear_rh_mm=24.0,
        oval_left_cold_kpa=172.0,
        oval_right_cold_kpa=228.0,
        superspeedway_left_cold_kpa=207.0,
        superspeedway_right_cold_kpa=241.0,
        oval_target_hot_left_kpa=(228.0, 252.0),
        oval_target_hot_right_kpa=(264.0, 292.0),
        baseline_sto_dry={
            "ultra_low": "superspeedway.sto",
            "low": "road_low_downforce.sto",
            "medium": "road_medium_downforce.sto",
            "high": "road_high_downforce.sto",
        },
        quirks_es=[
            "En ovalo usa presiones asimetricas (RF/RR mayores que LF/LR), camber positivo a la izquierda y Weight Jacker para ajustar subviraje en trafico.",
            "En circuito rutero es un monoplaza de alta carga sin ABS ni TC: calienta frenos y gomas antes de atacar.",
        ],
    ),
}

# Alias retrospectivo para mantener compatibilidad con perfiles guardados con el ID anterior porsche992gt3r
CAR_PROFILES["porsche992gt3r"] = CAR_PROFILES["porsche992rgt3"]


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
        notes_es="Compromiso clasico entre velocidad punta en Kemmel Straight y apoyo en Pouhon/Blanchimont.",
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
        notes_es="Minimo drag en recta, frenada muy estable para T1 y suspension capaz de absorber las chicanas.",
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
        notes_es="Curvas rapidas enlazadas (Esses y Outer Loop) que cargan fuerte el lado izquierdo (LF y LR).",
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
        notes_es="Losas de concreto muy bacheadas en Sunset Bend y T1: requiere amortiguacion absorbente y margen de altura.",
    ),
    "roadamerica": TrackProfile(
        track_id="roadamerica",
        name="Road America",
        length_km=6.515,
        downforce_level="low",
        kerb_severity="moderate",
        bumpiness="smooth",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=250,
        notes_es="Tres rectas largas con frenadas fuertes y el Kink a fondo: equilibra baja resistencia al avance con confianza trasera.",
    ),
    "brandshatch": TrackProfile(
        track_id="brandshatch",
        name="Brands Hatch Circuit (Grand Prix)",
        length_km=3.916,
        downforce_level="high",
        kerb_severity="moderate",
        bumpiness="moderate",
        braking_severity="medium",
        loaded_side="left_heavy",
        altitude_m=145,
        notes_es="Cambios de rasante en Paddock Hill y sector rápido en el bosque sin escapatorias: exige precision delantera.",
    ),
    "summitpoint": TrackProfile(
        track_id="summitpoint",
        name="Summit Point Raceway",
        length_km=3.219,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="moderate",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=185,
        notes_es="Recta principal larga hacia T1 cerrada seguida de sector trabado de inercia.",
    ),
    "limerock": TrackProfile(
        track_id="limerock",
        name="Lime Rock Park",
        length_km=2.414,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="moderate",
        braking_severity="light",
        loaded_side="left_heavy",
        altitude_m=170,
        notes_es="Pista corta y muy rapida casi toda a derechas: el lado izquierdo (LF y LR) sufre casi toda la temperatura.",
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
        notes_es="Asfalto de poco agarre cuando calienta y fuertes cambios de rasante (Sacacorchos). Prioriza traccion y carga aero.",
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
        notes_es="Esses rapidos en bajada + recta larga hacia T10a. Requiere atacar pianos altos en T3 y T5 sin desestabilizarse.",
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
        notes_es="Velocidad punta en el peralte es prioritaria, cuidando que el carro no toque fondo en el banking ni bloquee al Bus Stop.",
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
        notes_es="Primer sector de S enlazadas exige un frente preciso y agil en cambios de apoyo rapidos.",
    ),
    "interlagos": TrackProfile(
        track_id="interlagos",
        name="Autodromo Jose Carlos Pace (Interlagos)",
        length_km=4.309,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="moderate",
        braking_severity="medium",
        loaded_side="right_heavy",
        altitude_m=765,
        notes_es="Altitud elevada (765 m): el aire menos denso reduce ~8% la carga aerodinamica real frente al nivel del mar.",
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
        notes_es="Horquillas muy lentas seguidas de rectas: la traccion mecanica trasera marca toda la diferencia.",
    ),
    "nurburgring": TrackProfile(
        track_id="nurburgring",
        name="Nurburgring Grand-Prix-Strecke",
        length_km=5.148,
        downforce_level="high",
        kerb_severity="aggressive",
        bumpiness="moderate",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=620,
        notes_es="Clima fresco frecuente en Eifel y chicane NGK con pianos altos; necesita buena absorcion y rotacion en curvas medias.",
    ),
    "nurburgring_nordschleife": TrackProfile(
        track_id="nurburgring_nordschleife",
        name="Nurburgring Nordschleife (Industriefahrten / Touristen)",
        length_km=20.832,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="bumpy",
        braking_severity="medium",
        loaded_side="balanced",
        altitude_m=620,
        notes_es="Nordschleife puro de 20.8 km con fuertes compresiones (Fuchsrohre, Karussell): requiere margen extra de altura legal.",
    ),
    "nurburgring_combined": TrackProfile(
        track_id="nurburgring_combined",
        name="Nurburgring Combined (Gesamtstrecke 24h)",
        length_km=25.378,
        downforce_level="medium",
        kerb_severity="moderate",
        bumpiness="bumpy",
        braking_severity="heavy",
        loaded_side="balanced",
        altitude_m=620,
        notes_es="Trazado de 25.3 km con saltos y compresiones: iRacing exige alturas minimas mayores para superar la inspeccion tecnica.",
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
        notes_es="Rectas larguisimas (Mulsanne) que enfrian los neumaticos y frenadas fuertes a chicanas: requiere bajo aleron y frenada estable.",
    ),
    "lemans_bugatti": TrackProfile(
        track_id="lemans_bugatti",
        name="Circuit Bugatti (Le Mans)",
        length_km=4.185,
        downforce_level="medium",
        kerb_severity="aggressive",
        bumpiness="smooth",
        braking_severity="heavy",
        loaded_side="left_heavy",
        altitude_m=65,
        notes_es="Trazado corto y tecnico de Le Mans con frenadas frecuentes y chicanas de pianos altos.",
    ),
    # Circuitos de Ovalo y Superspeedway
    "charlotte_oval": TrackProfile(
        track_id="charlotte_oval",
        name="Charlotte Motor Speedway (Oval)",
        length_km=2.414,
        downforce_level="medium",
        kerb_severity="smooth",
        bumpiness="moderate",
        braking_severity="light",
        loaded_side="right_heavy",
        altitude_m=230,
        is_oval=True,
        notes_es="Ovalo intermedio de 1.5 millas con 24 grados de peralte: carga extrema en RF y RR y ajuste fino de Cross Weight.",
    ),
    "talladega": TrackProfile(
        track_id="talladega",
        name="Talladega Superspeedway",
        length_km=4.281,
        downforce_level="ultra_low",
        kerb_severity="smooth",
        bumpiness="smooth",
        braking_severity="light",
        loaded_side="right_heavy",
        altitude_m=170,
        is_oval=True,
        notes_es="Superspeedway de 2.66 millas y 33 grados de peralte a fondo en rebufo: presiones altas para minimizar resistencia al rodaje.",
    ),
    "daytona_oval": TrackProfile(
        track_id="daytona_oval",
        name="Daytona International Speedway (Oval)",
        length_km=4.023,
        downforce_level="ultra_low",
        kerb_severity="smooth",
        bumpiness="moderate",
        braking_severity="light",
        loaded_side="right_heavy",
        altitude_m=5,
        is_oval=True,
        notes_es="Superspeedway de 2.5 millas con baches en salida de curva 4: estabilidad en el draft y presiones altas de baja friccion.",
    ),
    "indianapolis_oval": TrackProfile(
        track_id="indianapolis_oval",
        name="Indianapolis Motor Speedway (Oval)",
        length_km=4.023,
        downforce_level="low",
        kerb_severity="smooth",
        bumpiness="smooth",
        braking_severity="light",
        loaded_side="right_heavy",
        altitude_m=222,
        is_oval=True,
        notes_es="Ovalo rectangular de 2.5 millas con poco peralte (9 grados): requiere rotacion limpia en trafico con Weight Jacker / Cross Weight.",
    ),
    "bristol": TrackProfile(
        track_id="bristol",
        name="Bristol Motor Speedway",
        length_km=0.858,
        downforce_level="high",
        kerb_severity="smooth",
        bumpiness="moderate",
        braking_severity="medium",
        loaded_side="right_heavy",
        altitude_m=450,
        is_oval=True,
        notes_es="Short oval de concreto de media milla con peralte muy alto: el neumatico delantero derecho (RF) sufre cargas enormes.",
    ),
    "martinsville": TrackProfile(
        track_id="martinsville",
        name="Martinsville Speedway",
        length_km=0.847,
        downforce_level="high",
        kerb_severity="moderate",
        bumpiness="moderate",
        braking_severity="heavy",
        loaded_side="right_heavy",
        altitude_m=310,
        is_oval=True,
        notes_es="Ovalo plano tipo clip ('Paperclip') con frenadas muy duras y traccion critica saliendo de curvas lentas.",
    ),
}


def _extract_setup_cold_pressures_kpa(raw_car_setup: Optional[Dict[str, Any]]) -> Tuple[float, float, float]:
    """
    Inspecciona `CarSetup` para descubrir las presiones iniciales reales del carro cuando no esta en el catalogo fijo.
    Retorna `(avg_all_kpa, avg_left_kpa, avg_right_kpa)`.
    """
    if not isinstance(raw_car_setup, dict) or not raw_car_setup:
        return (0.0, 0.0, 0.0)

    left_vals: List[float] = []
    right_vals: List[float] = []

    def _to_kpa(raw_v: Any) -> float:
        txt = str(raw_v or "").strip().lower().replace(",", ".")
        m = re.search(r"[-+]?\d+(?:\.\d+)?", txt)
        if not m:
            return 0.0
        val = float(m.group(0))
        if val <= 0:
            return 0.0
        if "psi" in txt or (val < 65.0 and "bar" not in txt and "kpa" not in txt):
            return val * 6.89476
        if "bar" in txt or val < 5.5:
            return val * 100.0
        return val

    def _walk(node: Any, parent_key: str = "") -> None:
        if not isinstance(node, dict):
            return
        pk = re.sub(r"[^a-z0-9]", "", parent_key.lower())
        for k, v in node.items():
            if isinstance(v, dict):
                _walk(v, str(k))
            elif str(k).lower() in ("startingpressure", "coldpressure"):
                kpa = _to_kpa(v)
                if 75.0 <= kpa <= 420.0:
                    if pk in ("leftfront", "leftfronttire", "lf", "leftrear", "leftreartire", "lr"):
                        left_vals.append(kpa)
                    elif pk in ("rightfront", "rightfronttire", "rf", "rightrear", "rightreartire", "rr"):
                        right_vals.append(kpa)

    _walk(raw_car_setup)
    all_vals = left_vals + right_vals
    if not all_vals:
        return (0.0, 0.0, 0.0)
    avg_all = round(sum(all_vals) / len(all_vals), 1)
    avg_l = round(sum(left_vals) / len(left_vals), 1) if left_vals else avg_all
    avg_r = round(sum(right_vals) / len(right_vals), 1) if right_vals else avg_all
    return (avg_all, avg_l, avg_r)


def resolve_car_profile(
    car_path: str,
    car_screen_name: str = "",
    raw_car_setup: Optional[Dict[str, Any]] = None,
) -> CarProfile:
    """
    Busca el perfil exacto del carro o construye dinamicamente uno calibrado
    leyendo las presiones legales y controles reales de `CarSetup` del SDK de iRacing.
    """
    norm_path = (car_path or "").strip().lower()
    norm_name = (car_screen_name or "").strip().lower()

    if norm_path in CAR_PROFILES:
        return CAR_PROFILES[norm_path]

    # Orden especifico de alias para evitar colisiones (ej. bmwm2g87 vs bmwm2csr)
    ordered_aliases = [
        ("bmwm2g87", "bmwm2g87"),
        ("m2g87", "bmwm2g87"),
        ("g87", "bmwm2g87"),
        ("m2 racing", "bmwm2g87"),
        ("bmwm2csr", "bmwm2csr"),
        ("m2cs", "bmwm2csr"),
        ("formulavee", "formulavee"),
        ("formula vee", "formulavee"),
        ("raygr22", "raygr22"),
        ("ff1600", "raygr22"),
        ("formula 1600", "raygr22"),
        ("mx5", "mx5 mx52016"),
        ("gr86", "toyotagr86"),
        ("m4evogt4", "bmwm4evogt4"),
        ("m4gt4", "bmwm4evogt4"),
        ("718", "porsche718gt4"),
        ("cayman", "porsche718gt4"),
        ("296gt3", "ferrari296gt3"),
        ("ferrari 296", "ferrari296gt3"),
        ("992rgt3", "porsche992rgt3"),
        ("992gt3", "porsche992rgt3"),
        ("911 gt3 r", "porsche992rgt3"),
        ("m4gt3", "bmwm4gt3"),
        ("z06", "chevyvettez06rgt3"),
        ("vette", "chevyvettez06rgt3"),
        ("dallaraf4", "dallaraf4"),
        ("fia f4", "dallaraf4"),
        ("ir18", "dallarair18"),
        ("ligier", "ligierjsp320"),
        ("jsp320", "ligierjsp320"),
        ("lmp3", "ligierjsp320"),
        ("963gtp", "porsche963gtp"),
        ("porsche 963", "porsche963gtp"),
        ("cadillacvseries", "cadillacvseriesrgtp"),
        ("991rsr", "porsche991rsr"),
        ("911 rsr", "porsche991rsr"),
        ("9922cup", "porsche9922cup"),
        ("992cup", "porsche9922cup"),
        ("911 cup", "porsche9922cup"),
        ("toyotacamry", "stockcars toyotacamry2022"),
        ("camarozl1", "stockcars toyotacamry2022"),
        ("mustang2022", "stockcars toyotacamry2022"),
        ("nextgen", "stockcars toyotacamry2022"),
        ("stockcars", "stockcars toyotacamry2022"),
        ("nascar", "stockcars toyotacamry2022"),
        ("arca", "stockcars toyotacamry2022"),
        ("trucks", "stockcars toyotacamry2022"),
        ("silverado", "stockcars toyotacamry2022"),
        ("tundra", "stockcars toyotacamry2022"),
        ("f150", "stockcars toyotacamry2022"),
        ("streetstock", "stockcars toyotacamry2022"),
    ]
    combined = f"{norm_path} {norm_name}"
    for key, target_id in ordered_aliases:
        if key in combined:
            return CAR_PROFILES[target_id]

    setup_dump = str(raw_car_setup or {}).lower()
    avg_cold, avg_left, avg_right = _extract_setup_cold_pressures_kpa(raw_car_setup)

    is_oval_stock = any(k in combined for k in ("latemodel", "modified", "legends", "superlatemodel", "sprintcar", "silvercrown"))
    is_gte = any(k in combined for k in ("gte", "c8r", "488gte", "m8gte", "fordgt"))
    is_gt3 = "gt3" in combined
    is_gt4 = "gt4" in combined
    is_gtp = any(k in combined for k in ("gtp", "lmdh", "lmp2", "arx06", "499p", "bmwmhybrid"))
    is_formula = any(k in combined for k in ("formula", "dallara", "sfl", "f3", "indy", "ir04", "lotus", "sf23", "w12", "w13"))

    has_aero = is_gt3 or is_gt4 or is_gtp or is_formula or ("wing" in setup_dump)
    has_abs = is_gt3 or is_gt4 or ("abssetting" in setup_dump)
    has_tc = is_gt3 or is_gt4 or is_gtp or ("tcsetting" in setup_dump or "tractioncontrol" in setup_dump)

    def _anchor_cold(default_min: float, default_opt: float) -> Tuple[float, float]:
        if 80.0 <= avg_cold <= 260.0 and abs(avg_right - avg_left) < 20.0:
            # Respetar la presion real del garaje como referencia segura para no recomendar presiones ilegales
            inferred_min = min(default_min, max(80.0, avg_cold - 3.5)) if abs(avg_cold - default_opt) <= 15.0 else max(80.0, avg_cold - 3.5)
            return (round(inferred_min, 1), round(avg_cold, 1))
        return (default_min, default_opt)

    if is_oval_stock:
        l_kpa = avg_left if avg_left > 75.0 else 138.0
        r_kpa = avg_right if avg_right > l_kpa + 15.0 else 276.0
        return CarProfile(
            car_id=norm_path or "dynamic_oval",
            name=car_screen_name or car_path or "Stock Car Ovalo",
            category="Oval",
            layout="front_engine_rwd",
            has_aero=has_aero,
            has_abs=False,
            has_tc=False,
            has_wet_tire_compound=False,
            min_cold_kpa=96.0,
            optimal_cold_26c_kpa=172.0,
            target_hot_kpa_min=190.0,
            target_hot_kpa_max=210.0,
            wet_cold_kpa=190.0,
            base_brake_bias=54.0,
            brake_bias_step=0.4,
            fuel_per_km_liters=0.50,
            tank_capacity_liters=70.0,
            default_series_minutes=35,
            is_oval_car=True,
            oval_left_cold_kpa=l_kpa,
            oval_right_cold_kpa=r_kpa,
            quirks_es=["Coche de ovalo detectado dinamicamente: presiones asimetricas izquierda/derecha y ajuste de Cross Weight activos."],
        )

    if is_gte:
        c_min, c_opt = _anchor_cold(165.0, 170.0)
        return CarProfile(
            car_id=norm_path or "dynamic_gte",
            name=car_screen_name or car_path or "GTE Detectado",
            category="GTE",
            layout="mid_engine_rwd",
            has_aero=True,
            has_abs=False,
            has_tc=True,
            has_wet_tire_compound=True,
            min_cold_kpa=c_min,
            optimal_cold_26c_kpa=c_opt,
            target_hot_kpa_min=c_opt + 11.0,
            target_hot_kpa_max=c_opt + 20.0,
            wet_cold_kpa=188.0,
            base_brake_bias=56.0,
            brake_bias_step=0.2,
            fuel_per_km_liters=0.53,
            tank_capacity_liters=98.0,
            default_series_minutes=45,
            quirks_es=["Vehiculo GTE sin ABS: cuida no bloquear ruedas traseras en asfalto frio."],
        )

    if is_gt3:
        c_min, c_opt = _anchor_cold(152.0, 157.0)
        return CarProfile(
            car_id=norm_path or "dynamic_gt3",
            name=car_screen_name or car_path or "GT3 Detectado",
            category="GT3",
            layout="mid_engine_rwd",
            has_aero=True,
            has_abs=True,
            has_tc=True,
            has_wet_tire_compound=True,
            min_cold_kpa=c_min,
            optimal_cold_26c_kpa=c_opt,
            target_hot_kpa_min=175.0,
            target_hot_kpa_max=185.0,
            wet_cold_kpa=186.0,
            base_brake_bias=53.5,
            brake_bias_step=0.2,
            fuel_per_km_liters=0.66,
            tank_capacity_liters=105.0,
            default_series_minutes=40,
            min_front_rh_mm=50.0,
            min_rear_rh_mm=52.0,
            quirks_es=["Perfil GT3 adaptado dinamicamente a partir de los parametros reales de tu garaje."],
        )

    if is_gt4:
        c_min, c_opt = _anchor_cold(172.0, 176.0)
        return CarProfile(
            car_id=norm_path or "dynamic_gt4",
            name=car_screen_name or car_path or "GT4 Detectado",
            category="GT4",
            layout="front_engine_rwd",
            has_aero=True,
            has_abs=True,
            has_tc=True,
            has_wet_tire_compound=True,
            min_cold_kpa=c_min,
            optimal_cold_26c_kpa=c_opt,
            target_hot_kpa_min=c_opt + 10.0,
            target_hot_kpa_max=c_opt + 20.0,
            wet_cold_kpa=190.0,
            base_brake_bias=55.5,
            brake_bias_step=0.3,
            fuel_per_km_liters=0.56,
            tank_capacity_liters=90.0,
            default_series_minutes=30,
            quirks_es=["Perfil GT4 adaptado dinamicamente leyendo tu garaje actual."],
        )

    if is_formula or is_gtp:
        def_min = 145.0 if is_formula else 152.0
        def_opt = 150.0 if is_formula else 155.0
        c_min, c_opt = _anchor_cold(def_min, def_opt)
        return CarProfile(
            car_id=norm_path or "dynamic_aero",
            name=car_screen_name or car_path or "Monoplaza / Prototipo",
            category="Prototype" if is_gtp else "Formula",
            layout="mid_engine_rwd",
            has_aero=has_aero,
            has_abs=has_abs,
            has_tc=has_tc,
            has_wet_tire_compound=True,
            min_cold_kpa=c_min,
            optimal_cold_26c_kpa=c_opt,
            target_hot_kpa_min=c_opt + 16.0,
            target_hot_kpa_max=c_opt + 27.0,
            wet_cold_kpa=c_opt + 24.0,
            base_brake_bias=54.5,
            brake_bias_step=0.25,
            fuel_per_km_liters=0.48 if is_formula else 0.59,
            tank_capacity_liters=55.0 if is_formula else 90.0,
            default_series_minutes=25 if is_formula else 45,
            oval_left_cold_kpa=avg_left if avg_left > 100 else 172.0,
            oval_right_cold_kpa=avg_right if avg_right > avg_left + 15 else 235.0,
            quirks_es=[
                "Alta sensibilidad aerodinamica y ausencia de ABS: calienta frenos y neumaticos gradualmente en la vuelta de salida."
            ],
        )

    c_min, c_opt = _anchor_cold(155.0, 165.0)
    return CarProfile(
        car_id=norm_path or "dynamic_car",
        name=car_screen_name or car_path or "Vehiculo iRacing",
        category="Dynamic",
        layout="front_engine_rwd",
        has_aero=has_aero,
        has_abs=has_abs,
        has_tc=has_tc,
        has_wet_tire_compound=True,
        min_cold_kpa=c_min,
        optimal_cold_26c_kpa=c_opt,
        target_hot_kpa_min=c_opt + 14.0,
        target_hot_kpa_max=c_opt + 24.0,
        wet_cold_kpa=c_opt + 18.0,
        base_brake_bias=56.0,
        brake_bias_step=0.3,
        fuel_per_km_liters=0.55,
        tank_capacity_liters=75.0,
        default_series_minutes=25,
        oval_left_cold_kpa=avg_left if avg_left > 80 else 138.0,
        oval_right_cold_kpa=avg_right if avg_right > avg_left + 15 else 276.0,
        quirks_es=["Perfil dinamico calibrado automaticamente a partir de las presiones y llaves reales de tu garaje."],
    )


def resolve_track_profile(
    track_name: str,
    track_display_name: str = "",
    track_length_km: float = 4.5,
    altitude_m: int = 150,
    track_type: str = "",
) -> TrackProfile:
    """
    Busca la pista en el catalogo calibrado o infiere sus demandas tecnicas (incluyendo Ovalo vs Ruta)
    a partir de `WeekendInfo` (`TrackType`, `TrackLength`, `TrackAltitude`).
    """
    norm_id = (track_name or "").strip().lower()
    if norm_id in TRACK_PROFILES:
        return TRACK_PROFILES[norm_id]

    combined = f"{track_name} {track_display_name}".lower()
    tt = (track_type or "").strip().lower()
    is_oval_session = (
        ("oval" in tt or "speedway" in tt)
        and "road" not in tt
        and "roval" not in combined
        and "combined" not in combined
    )

    if is_oval_session:
        oval_keywords = [
            ("talladega", "talladega"),
            ("daytona", "daytona_oval"),
            ("charlotte", "charlotte_oval"),
            ("indianapolis", "indianapolis_oval"),
            ("bristol", "bristol"),
            ("martinsville", "martinsville"),
        ]
        for kw, tid in oval_keywords:
            if kw in combined:
                return TRACK_PROFILES[tid]

        df = "ultra_low" if ("super" in tt or track_length_km >= 3.8) else ("high" if track_length_km < 1.5 else "medium")
        brk = "heavy" if track_length_km < 1.3 else "light"
        return TrackProfile(
            track_id=norm_id.replace(" ", "_") or "dynamic_oval",
            name=track_display_name or track_name or "Ovalo Detectado",
            length_km=max(0.4, track_length_km),
            downforce_level=df,
            kerb_severity="smooth",
            bumpiness="moderate",
            braking_severity=brk,
            loaded_side="right_heavy",
            altitude_m=altitude_m,
            is_oval=True,
            notes_es="Ovalo detectado desde WeekendInfo: presiones asimetricas (RF/RR mayores que LF/LR) y balance por Cross Weight.",
        )

    ordered_road_keywords = [
        ("charlotte_oval", "charlotte_oval"),
        ("daytona_oval", "daytona_oval"),
        ("indianapolis_oval", "indianapolis_oval"),
        ("talladega", "talladega"),
        ("bristol", "bristol"),
        ("martinsville", "martinsville"),
        ("combined", "nurburgring_combined"),
        ("gesamtstrecke", "nurburgring_combined"),
        ("24h", "nurburgring_combined"),
        ("nordschleife", "nurburgring_nordschleife"),
        ("bugatti", "lemans_bugatti"),
        ("lemans", "lemans"),
        ("le mans", "lemans"),
        ("road america", "roadamerica"),
        ("roadamerica", "roadamerica"),
        ("brands hatch", "brandshatch"),
        ("brandshatch", "brandshatch"),
        ("summit", "summitpoint"),
        ("lime rock", "limerock"),
        ("limerock", "limerock"),
        ("spa", "spa"),
        ("monza", "monza"),
        ("watkins", "watkinsglen"),
        ("sebring", "sebring"),
        ("laguna", "lagunaseca"),
        ("road atlanta", "roadatlanta"),
        ("roadatlanta", "roadatlanta"),
        ("daytona", "daytona"),
        ("suzuka", "suzuka"),
        ("interlagos", "interlagos"),
        ("jose carlos pace", "interlagos"),
        ("okayama", "okayama"),
        ("nurburgring", "nurburgring"),
        ("nürburgring", "nurburgring"),
    ]
    for kw, tid in ordered_road_keywords:
        if kw in combined:
            return TRACK_PROFILES[tid]

    downforce = "medium"
    if any(k in combined for k in ("bathurst", "roval", "baku")):
        downforce = "low"
    elif track_length_km < 3.8 or any(k in combined for k in ("hungaroring", "zandvoort", "oulton", "barcelona", "imola")):
        downforce = "high"

    bumpiness = "bumpy" if any(k in combined for k in ("belle isle", "long beach", "chicago", "detroit")) else "moderate"

    return TrackProfile(
        track_id=norm_id.replace(" ", "_") or "dynamic_track",
        name=track_display_name or track_name or "Circuito Detectado",
        length_km=max(0.5, track_length_km),
        downforce_level=downforce,
        kerb_severity="moderate",
        bumpiness=bumpiness,
        braking_severity="medium",
        loaded_side="balanced",
        altitude_m=altitude_m,
        is_oval=False,
        notes_es="Perfil inferido automaticamente desde los datos WeekendInfo de tu sesion de iRacing.",
    )
