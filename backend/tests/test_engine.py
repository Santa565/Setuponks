"""Pruebas automatizadas del motor físico v1.1.0 (unidades PSI/gal/in + kPa/L/mm, rutas universales CarSetup y API)."""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient
from main import app
from setup_engine import DriverComfortProfile, SetupEngineerEngine


client = TestClient(app)


def test_hot_track_lowers_starting_pressures_and_alerts():
    res_hot = client.post("/api/mock", json={
        "car_path": "ferrari296gt3",
        "track_id": "spa",
        "track_temp_c": 44.0,
        "track_wetness": 1,
        "is_fixed_setup": False,
        "use_imperial_units": False,
        "reset_garage": True,
    })
    assert res_hot.status_code == 200
    data_hot = res_hot.json()
    hot_items = {i["id"]: i for i in data_hot["plan"]["checklist"]}
    assert any(a["severity"] == "hot" for a in data_hot["plan"]["alerts"])

    res_cold = client.post("/api/mock", json={
        "track_temp_c": 18.0,
        "reset_garage": True,
    })
    data_cold = res_cold.json()
    cold_items = {i["id"]: i for i in data_cold["plan"]["checklist"]}

    p_hot = float(hot_items["pressure_leftfront"]["mock_apply_value"].split()[0])
    p_cold = float(cold_items["pressure_leftfront"]["mock_apply_value"].split()[0])
    assert p_hot < p_cold
    assert p_hot >= 152


def test_imperial_units_psi_gallons_inches_turn_green_100_percent():
    """Verifica que cuando iRacing está en unidades inglesas (psi, gal, in), todos los pasos pasen a verde al aplicar."""
    res = client.post("/api/mock", json={
        "car_path": "ferrari296gt3",
        "track_id": "watkinsglen",
        "track_temp_c": 41.0,
        "track_wetness": 1,
        "is_fixed_setup": False,
        "use_imperial_units": True,
        "reset_garage": True,
    }).json()

    items = {i["id"]: i for i in res["plan"]["checklist"]}
    assert "psi" in items["pressure_leftfront"]["recommended_value"]
    assert "gal" in items["fuel_level"]["recommended_value"]
    assert "in" in items["rear_ride_height"]["recommended_value"]

    applied = client.post("/api/mock/apply", json={"item_id": "all"}).json()
    assert applied["plan"]["comfort_score"] == 100
    assert applied["plan"]["matched_count"] == applied["plan"]["total_count"]


def test_alternate_iracing_carsetup_structure_lf_and_word_arbs():
    """Simula un carro real con estructura `Tires -> LF` en bar y barras por palabra `Soft/Medium/Firm`."""
    engine = SetupEngineerEngine()
    raw_car_setup = {
        "UpdateCount": 3,
        "Tires": {
            "LF": {"StartingPressure": "1.76 bar"},
            "RF": {"StartingPressure": "1.76 bar"},
            "LR": {"StartingPressure": "1.76 bar"},
            "RR": {"StartingPressure": "1.76 bar"},
        },
        "Suspension": {
            "Front": {"SwayBar": "Medium", "BrakeBias": "57.0%"},
            "Rear": {"SwayBar": "Medium", "FuelLevel": "20.0 L"},
        },
    }
    snap = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "car": {"raw_car_path": "mx5 mx52016", "name": "Global Mazda MX-5 Cup"},
        "track": {"track_id": "okayama", "name": "Okayama", "length_km": 3.7, "altitude_m": 240},
        "conditions": {"track_temp_c": 38.0, "wind_speed_kmh": 10.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 20.0, "measured_fuel_per_lap_liters": 1.6},
        "live_controls": {"dc_brake_bias": 58.0},
        "raw_car_setup": raw_car_setup,
        "baseline_car_setup": raw_car_setup,
    }
    plan = engine.generate_plan(snap, DriverComfortProfile(balance_style="safe"))
    by_id = {i["id"]: i for i in plan["checklist"]}
    assert "bar" in by_id["pressure_leftfront"]["recommended_value"]
    assert by_id["front_arb"]["recommended_value"] == "Firm"
    assert by_id["rear_arb"]["recommended_value"] == "Soft"
    # dc_brake_bias = 58.0 coincide con base 57.0 + 0.6 (safe) + 0.4 (high_stability) = 58.0!
    assert by_id["brake_bias"]["status"] == "matched"


def test_rain_switches_compound_softens_arbs_and_raises_wing():
    res = client.post("/api/mock", json={
        "car_path": "bmwm4gt3",
        "track_id": "monza",
        "track_temp_c": 21.0,
        "track_wetness": 5,
        "use_imperial_units": False,
        "reset_garage": True,
    })
    assert res.status_code == 200
    plan = res.json()["plan"]
    items = {i["id"]: i for i in plan["checklist"]}
    assert items["tire_compound"]["recommended_value"] == "Wet"
    assert int(items["front_arb"]["mock_apply_value"]) <= 2
    assert int(items["rear_arb"]["mock_apply_value"]) <= 2
    assert any(a["severity"] == "rain" for a in plan["alerts"])


def test_esports_vs_safe_mode_produces_aggressive_trim():
    client.post("/api/mock", json={
        "car_path": "ferrari296gt3",
        "track_id": "spa",
        "track_temp_c": 28.0,
        "track_wetness": 1,
        "use_imperial_units": False,
        "reset_garage": True,
    })
    safe_plan = client.post("/api/comfort", json={
        "balance_style": "safe",
        "brake_stability": "high_stability",
    }).json()["plan"]
    esports_plan = client.post("/api/comfort", json={
        "balance_style": "esports",
        "brake_stability": "trail_rotation",
    }).json()["plan"]

    safe_items = {i["id"]: i for i in safe_plan["checklist"]}
    esp_items = {i["id"]: i for i in esports_plan["checklist"]}

    # Esports debe llevar freno más atrás, menos alerón, más rake trasero, menos TC y menos peso de combustible
    assert float(esp_items["brake_bias"]["mock_apply_value"].replace("%", "")) < float(safe_items["brake_bias"]["mock_apply_value"].replace("%", ""))
    assert int(esp_items["rear_wing"]["mock_apply_value"].split()[0]) < int(safe_items["rear_wing"]["mock_apply_value"].split()[0])
    assert float(esp_items["rear_ride_height"]["mock_apply_value"].split()[0]) > float(safe_items["rear_ride_height"]["mock_apply_value"].split()[0])
    assert int(esp_items["traction_control"]["mock_apply_value"]) < int(safe_items["traction_control"]["mock_apply_value"])
    assert esports_plan["fuel_plan"]["recommended_start_liters"] < safe_plan["fuel_plan"]["recommended_start_liters"]


def test_spanish_gte_garage_porsche_911_rsr_lemans_format():
    """Valida exactamente la estructura real en español del Porsche 911 RSR en Le Mans (Seco, 6-5, 3.0°, 4 (TC-CON))."""
    engine = SetupEngineerEngine()
    spanish_setup = {
        "UpdateCount": 12,
        "TiresAero": {
            "TireType": {"TireType": "Seco"},
            "LeftFront": {"StartingPressure": "169 kPa"},
            "RightFront": {"StartingPressure": "169 kPa"},
            "LeftRear": {"StartingPressure": "169 kPa"},
            "RightRear": {"StartingPressure": "169 kPa"},
            "AeroBalanceCalc": {"WingSetting": "3.0°", "RearRhAtSpeed": "68 mm"},
        },
        "Chassis": {
            "Front": {"ArbBlades": "Fina", "ArbSetting": "6-5", "FuelLevel": "49.5 L"},
            "Rear": {"ArbBlades": "Fina", "ArbSetting": "2-2", "WingSetting": "3.0°"},
            "LeftRear": {"RideHeight": "50.5 mm"},
            "InCarDials": {"BrakePressureBias": "56.2%", "TractionControlSetting1": "4 (TC-CON)"},
        },
        "Drivetrain": {"Differential": {"DiffPreload": "100 Nm"}},
    }
    snap = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "car": {"raw_car_path": "porsche991rsr", "name": "Porsche 911 RSR"},
        "track": {"track_id": "lemans", "name": "Circuit des 24 Heures du Mans", "length_km": 13.626, "altitude_m": 65},
        "conditions": {"track_temp_c": 18.9, "wind_speed_kmh": 8.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 49.5, "measured_fuel_per_lap_liters": 7.14},
        "live_controls": {},
        "raw_car_setup": spanish_setup,
        "baseline_car_setup": spanish_setup,
    }
    plan = engine.generate_plan(snap, DriverComfortProfile(balance_style="esports"))
    by_id = {i["id"]: i for i in plan["checklist"]}
    assert by_id["tire_compound"]["status"] == "matched"
    assert by_id["tire_compound"]["recommended_value"] == "Seco"
    assert by_id["front_arb"]["recommended_value"] == "5-5"
    assert by_id["rear_arb"]["recommended_value"] == "3-3"
    assert by_id["rear_wing"]["setup_path"] == ["Chassis", "Rear", "WingSetting"]
    assert by_id["rear_wing"]["recommended_value"] == "2.0°"
    assert by_id["traction_control"]["recommended_value"] == "2 (TC-CON)"
    assert "abs_setting" not in by_id


def test_porsche_992_cup_nurburgring_combined_spanish_names():
    """Valida que Porsche 911 Cup (992.2) en Nürburgring Combined use 25.38 km, SpringPerchOffset, (ABS)/(TC) y nombres españoles."""
    engine = SetupEngineerEngine()
    cup_setup = {
        "UpdateCount": 16,
        "Tires": {
            "TireType": {"TireType": "Seco"},
            "LeftFront": {"StartingPressure": "162 kPa"},
            "RightFront": {"StartingPressure": "162 kPa"},
            "LeftRear": {"StartingPressure": "162 kPa"},
            "RightRear": {"StartingPressure": "162 kPa"},
        },
        "Chassis": {
            "Front": {"ArbSetting": 2, "FuelLevel": "45.0 L"},
            "LeftRear": {"RideHeight": "109.4 mm", "SpringPerchOffset": "-0.50 mm"},
            "RightRear": {"RideHeight": "109.4 mm", "SpringPerchOffset": "-0.50 mm"},
            "InCarDials": {"AbsSetting": "3 (ABS)", "TcSetting": "1 (TC)", "BrakePressureBias": "50.5%"},
            "Rear": {"ArbSetting": 3, "WingAngle": 6},
        },
    }
    snap = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "car": {"raw_car_path": "porsche9922cup", "name": "Porsche 911 Cup (992.2)"},
        "track": {"track_id": "nurburgring combined", "name": "Gesamtstrecke 24h", "length_km": 25.378, "altitude_m": 620},
        "conditions": {"track_temp_c": 26.3, "wind_speed_kmh": 5.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 45.0, "measured_fuel_per_lap_liters": 13.13},
        "live_controls": {},
        "raw_car_setup": cup_setup,
        "baseline_car_setup": cup_setup,
    }
    plan = engine.generate_plan(snap, DriverComfortProfile(balance_style="safe"))
    by_id = {i["id"]: i for i in plan["checklist"]}
    assert "NEUMÁTICOS" in by_id["pressure_leftfront"]["garage_location_es"]
    assert "(ABS)" in by_id["abs_setting"]["recommended_value"]
    assert "(TC)" in by_id["traction_control"]["recommended_value"]
    assert "SpringPerchOffset" in by_id["rear_ride_height"]["setup_path"]
    assert "CHASIS" in by_id["rear_wing"]["garage_location_es"]


def test_driver_profile_registration_and_semver_updater():
    from updater import is_newer_version
    assert is_newer_version("v1.3.1", "1.3.0") is True
    assert is_newer_version("v2.0.0", "1.3.0") is True
    assert is_newer_version("v1.3.0", "1.3.0") is False
    assert is_newer_version("v1.2.2", "1.3.0") is False

    res = client.post("/api/profile", json={
        "name": "Santy",
        "email": "santy@ejemplo.com",
        "accepted_terms": True,
        "newsletter_opt_in": True,
    })
    assert res.status_code == 200
    prof = res.json()["driver_profile"]
    assert prof["name"] == "Santy"
    assert prof["accepted_terms"] is True


def test_saved_car_track_combo_prompts_user_on_reentry():
    """Verifica que al guardar opciones para Carro + Pista y volver a entrar, avise y permita restaurar o adaptar uno nuevo."""
    client.post("/api/mock", json={"car_path": "porsche9922cup", "track_id": "spa", "track_temp_c": 27.0, "reset_garage": True})
    client.post("/api/comfort", json={
        "balance_style": "esports",
        "kerb_absorption": "soft",
        "active_symptoms": ["entry_understeer", "kerb_bounce"],
    })
    save_res = client.post("/api/combo/save", json={}).json()
    assert save_res["result"]["ok"] is True
    assert save_res["state"]["saved_combo"]["exists"] is True
    assert save_res["state"]["saved_combo"]["decision"] == "loaded_saved"

    # Cambiar a otro carro y pista limpia las respuestas temporales
    other = client.post("/api/mock", json={"car_path": "mx5 mx52016", "track_id": "okayama"}).json()
    assert other["comfort"]["active_symptoms"] == []

    # Volver al Porsche 992 Cup en Spa dispara el aviso pending_choice sin forzar hasta que el usuario elija
    reenter = client.post("/api/mock", json={"car_path": "porsche9922cup", "track_id": "spa"}).json()
    assert reenter["saved_combo"]["exists"] is True
    assert reenter["saved_combo"]["decision"] == "pending_choice"

    # Si elige instalar el que ya tenía, restaura modo esports, pianos suaves y las 2 respuestas guardadas
    restored = client.post("/api/combo/apply-saved").json()["state"]
    assert restored["saved_combo"]["decision"] == "loaded_saved"
    assert restored["comfort"]["balance_style"] == "esports"
    assert restored["comfort"]["kerb_absorption"] == "soft"
    assert set(restored["comfort"]["active_symptoms"]) == {"entry_understeer", "kerb_bounce"}

    # Y si elige adaptar uno nuevo, limpia síntomas para recalcular desde cero
    fresh = client.post("/api/combo/adapt-new").json()["state"]
    assert fresh["saved_combo"]["decision"] == "new_adapted"
    assert fresh["comfort"]["active_symptoms"] == []


def test_porsche_992_cup_tech_inspection_guardian_and_perch_direction():
    """
    Valida el bug real reportado en WhatsApp (Porsche 992.2 Cup en Nurburgring Combined):
    1) Con altura ilegal (74.5 mm / 107.6 mm Demasiado bajo o PassedTech=0), Setuponks detecta tech_inspection_passed=False,
       emite alerta tech_error, limita comfort_score <= 42 y mueve SpringPerchOffset hacia NEGATIVO (-) para SUBIR el coche.
    2) En carrera oficial de 3 vueltas, el combustible recomendado ronda 42-46 L (no 66 L).
    3) Con carrera larga (60 min / mas gasolina), compensa preventivamente el SpringPerchOffset delantero hacia negativo.
    """
    from iracing_connector import inspect_car_setup_tech_and_heights

    engine = SetupEngineerEngine()
    failed_cup_setup = {
        "UpdateCount": 20,
        "Tires": {
            "TireType": {"TireType": "Seco"},
            "LeftFront": {"StartingPressure": "162 kPa"},
            "RightFront": {"StartingPressure": "162 kPa"},
            "LeftRear": {"StartingPressure": "162 kPa"},
            "RightRear": {"StartingPressure": "162 kPa"},
        },
        "Chassis": {
            "Front": {"ArbSetting": 2, "ToeIn": "-2.1 mm", "FuelLevel": "66.0 L"},
            "LeftFront": {"RideHeight": "74.5 mm", "SpringPerchOffset": "0.50 mm"},
            "RightFront": {"RideHeight": "74.5 mm", "SpringPerchOffset": "0.50 mm"},
            "LeftRear": {"RideHeight": "107.6 mm Demasiado bajo", "SpringPerchOffset": "1.00 mm"},
            "RightRear": {"RideHeight": "107.6 mm Demasiado bajo", "SpringPerchOffset": "1.00 mm"},
            "InCarDials": {
                "AbsSetting": "2 (ABS)",
                "TcSetting": "1 (TC)",
                "ThrottleSetting": "2 (ATH)",
                "BrakePressureBias": "48.7%",
            },
            "Rear": {"ArbSetting": 6, "WingAngle": 5},
        },
    }
    tech_st = inspect_car_setup_tech_and_heights(failed_cup_setup, driver_passed_tech=0)
    assert tech_st["sdk_passed_tech"] is False

    snap_fail = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "race_format": {"official_race_laps": 3, "official_race_minutes": 0.0, "has_official_race": True},
        "tech_state": tech_st,
        "car": {
            "raw_car_path": "porsche9922cup",
            "name": "Porsche 911 Cup (992.2)",
            "tank_capacity_liters": 110.0,
            "max_fuel_pct": 1.0,
            "effective_max_fuel_liters": 110.0,
            "driver_est_lap_s": 489.6,
        },
        "track": {
            "track_id": "nurburgring_combined",
            "name": "Gesamtstrecke 24h",
            "length_km": 25.378,
            "altitude_m": 620,
        },
        "conditions": {"track_temp_c": 26.0, "wind_speed_kmh": 5.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 66.0, "measured_fuel_per_lap_liters": 13.13, "best_lap_seconds": 501.9},
        "live_controls": {},
        "raw_car_setup": failed_cup_setup,
        "baseline_car_setup": failed_cup_setup,
    }
    plan_fail = engine.generate_plan(snap_fail, DriverComfortProfile(balance_style="safe"))
    assert plan_fail["tech_inspection_passed"] is False
    assert plan_fail["comfort_score"] <= 42
    assert any(a["severity"] == "tech_error" for a in plan_fail["alerts"])

    # Combustible exacto para 3 vueltas oficiales en Nordschleife Combined (~42-46.5 L, nunca 66 L)
    rec_fuel = plan_fail["fuel_plan"]["recommended_start_liters"]
    assert 41.0 <= rec_fuel <= 46.8

    items_fail = {i["id"]: i for i in plan_fail["checklist"]}
    # Para subir el coche de 74.5 mm y 107.6 mm, SpringPerchOffset debe moverse a un valor MENOR (mas negativo) que 0.50 y 1.00
    f_perch_rec = float(items_fail["front_ride_height"]["mock_apply_value"].split()[0])
    r_perch_rec = float(items_fail["rear_ride_height"]["mock_apply_value"].split()[0])
    assert f_perch_rec < 0.50
    assert r_perch_rec < 1.00
    assert items_fail["front_ride_height"]["status"] == "adjust"
    assert items_fail["rear_ride_height"]["status"] == "adjust"

    # Ahora con setup legal (75.3 mm / 109.1 mm, 45.0 L) pero pidiendo carrera larga de 60 min (~95 L):
    # debe compensar el asiento delantero hacia negativo para que el peso extra de gasolina no lo hunda bajo 75.0 mm
    legal_cup_setup = {
        "UpdateCount": 1,
        "Tires": {
            "TireType": {"TireType": "Seco"},
            "LeftFront": {"StartingPressure": "162 kPa"},
            "RightFront": {"StartingPressure": "162 kPa"},
            "LeftRear": {"StartingPressure": "162 kPa"},
            "RightRear": {"StartingPressure": "162 kPa"},
        },
        "Chassis": {
            "Front": {"ArbSetting": 2, "ToeIn": "-2.1 mm", "FuelLevel": "45.0 L"},
            "LeftFront": {"RideHeight": "75.3 mm", "SpringPerchOffset": "0.50 mm"},
            "RightFront": {"RideHeight": "75.3 mm", "SpringPerchOffset": "0.50 mm"},
            "LeftRear": {"RideHeight": "109.1 mm", "SpringPerchOffset": "-0.25 mm"},
            "RightRear": {"RideHeight": "109.1 mm", "SpringPerchOffset": "-0.25 mm"},
            "InCarDials": {"AbsSetting": "2 (ABS)", "TcSetting": "1 (TC)", "ThrottleSetting": "2 (ATH)", "BrakePressureBias": "48.7%"},
            "Rear": {"ArbSetting": 6, "WingAngle": 5},
        },
    }
    snap_endurance = dict(snap_fail)
    snap_endurance["raw_car_setup"] = legal_cup_setup
    snap_endurance["baseline_car_setup"] = legal_cup_setup
    snap_endurance["tech_state"] = inspect_car_setup_tech_and_heights(legal_cup_setup, driver_passed_tech=1)
    snap_endurance["telemetry"] = {"tires": {}, "fuel_level_liters": 45.0, "measured_fuel_per_lap_liters": 13.13, "best_lap_seconds": 501.9}

    plan_endur = engine.generate_plan(
        snap_endurance,
        DriverComfortProfile(balance_style="esports", session_goal="endurance", race_minutes=60, use_official_race_duration=False),
    )
    endur_items = {i["id"]: i for i in plan_endur["checklist"]}
    assert float(endur_items["front_ride_height"]["mock_apply_value"].split()[0]) < 0.50
    # Y en Esports el rake trasero tambien sube (SpringPerchOffset mas negativo que -0.25 mm, nunca +1.00 mm!)
    assert float(endur_items["rear_ride_height"]["mock_apply_value"].split()[0]) < -0.25


def test_nascar_and_indycar_oval_asymmetric_pressures_and_wedge():
    """Verifica presiones asimetricas reales en Ovalos (RF/RR >> LF/LR), alerta si eran iguales, y CrossWeight/WeightJacker."""
    res_oval = client.post("/api/mock", json={
        "car_path": "stockcars toyotacamry2022",
        "track_id": "charlotte_oval",
        "track_temp_c": 34.0,
        "track_wetness": 1,
        "use_imperial_units": False,
        "reset_garage": True,
    }).json()
    assert res_oval["session"]["track"]["is_oval"] is True

    safe_oval = client.post("/api/comfort", json={"balance_style": "safe", "brake_stability": "high_stability"}).json()["plan"]
    esp_oval = client.post("/api/comfort", json={"balance_style": "esports", "brake_stability": "trail_rotation"}).json()["plan"]

    s_items = {i["id"]: i for i in safe_oval["checklist"]}
    e_items = {i["id"]: i for i in esp_oval["checklist"]}

    lf_kpa = float(s_items["pressure_leftfront"]["mock_apply_value"].split()[0])
    lr_kpa = float(s_items["pressure_leftrear"]["mock_apply_value"].split()[0])
    rf_kpa = float(s_items["pressure_rightfront"]["mock_apply_value"].split()[0])
    rr_kpa = float(s_items["pressure_rightrear"]["mock_apply_value"].split()[0])

    # En NASCAR Charlotte Oval: lado derecho (~276 kPa) debe superar al izquierdo (~138 kPa) por mas de 100 kPa
    assert rf_kpa >= lf_kpa + 100.0
    assert rr_kpa >= lr_kpa + 100.0

    # En NASCAR el Wedge real editable (< >) es el collarin/asiento Trasero Izquierdo (LR):
    # mas negativo/menor mm en Safe (mas Wedge) vs mayor mm en Esports (menos Wedge, mas rotacion)
    lr_collar_safe = float(s_items["cross_weight"]["mock_apply_value"].split()[0])
    lr_collar_esp = float(e_items["cross_weight"]["mock_apply_value"].split()[0])
    assert lr_collar_safe < lr_collar_esp
    assert "LeftRear" in s_items["cross_weight"]["setup_path"]

    # Si un usuario tenia las 4 ruedas iguales (error de setup rutero en ovalo), debe alertar y corregir a asimetrico
    engine = SetupEngineerEngine()
    wrong_sym_oval_setup = {
        "UpdateCount": 1,
        "Tires": {
            "LeftFront": {"ColdPressure": "172 kPa"},
            "RightFront": {"ColdPressure": "172 kPa"},
            "LeftRear": {"ColdPressure": "172 kPa"},
            "RightRear": {"ColdPressure": "172 kPa"},
        },
        "Chassis": {"Front": {"CrossWeight": "54.7%", "FrontBrakeBias": "51.0%"}},
    }
    snap_sym = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "car": {"raw_car_path": "stockcars toyotacamry2022", "name": "NASCAR Next Gen"},
        "track": {"track_id": "charlotte_oval", "name": "Charlotte Oval", "is_oval": True, "oval_subtype": "intermediate_oval", "length_km": 2.41},
        "conditions": {"track_temp_c": 32.0, "wind_speed_kmh": 5.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 70.0, "measured_fuel_per_lap_liters": 1.19},
        "live_controls": {},
        "raw_car_setup": wrong_sym_oval_setup,
        "baseline_car_setup": wrong_sym_oval_setup,
    }
    fixed_plan = engine.generate_plan(snap_sym, DriverComfortProfile(balance_style="safe"))
    assert any(a["severity"] == "oval" for a in fixed_plan["alerts"])
    fixed_items = {i["id"]: i for i in fixed_plan["checklist"]}
    assert float(fixed_items["pressure_rightfront"]["mock_apply_value"].split()[0]) > float(fixed_items["pressure_leftfront"]["mock_apply_value"].split()[0]) + 100.0


def test_porsche_963_gtp_arbadj_and_gte_bop_50_percent_cap():
    """Verifica ArbAdj numerico (ignorando 'Conectado') + PushrodLengthOffset en 963 GTP, y tope BoP 50% (49.5 L) en 911 RSR."""
    engine = SetupEngineerEngine()
    gtp_setup = {
        "UpdateCount": 5,
        "TiresAero": {
            "TireType": {"TireType": "Seco"},
            "LeftFront": {"StartingPressure": "152 kPa"},
            "RightFront": {"StartingPressure": "152 kPa"},
            "LeftRearTire": {"StartingPressure": "152 kPa"},
            "RightRearTire": {"StartingPressure": "152 kPa"},
            "AeroSettings": {"RearWingAngle": "17°"},
        },
        "Chassis": {
            "Front": {"ArbSetting": "Conectado", "ArbAdj": 3, "ToeIn": "-1.5 mm", "PushrodLengthOffset": "-13.0 mm"},
            "LeftFront": {"RideHeight": "30.2 mm"},
            "RightFront": {"RideHeight": "30.2 mm"},
            "LeftRear": {"RideHeight": "47.8 mm", "ToeIn": "-0.5 mm"},
            "RightRear": {"RideHeight": "47.8 mm", "ToeIn": "-0.5 mm"},
            "Rear": {"ArbSize": "Medio", "ArbAdj": 8, "PushrodLengthOffset": "18.0 mm"},
        },
        "Dampers": {
            "FrontHeave": {"LsCompDamping": "4 clics"},
            "LeftRear": {"LsRbdDamping": "6 clics"},
            "RightRear": {"LsRbdDamping": "6 clics"},
        },
        "BrakesDriveUnit": {
            "BrakeSpec": {"BrakePressureBias": "49.50%"},
            "Fuel": {"FuelLevel": "58.0 L"},
            "TractionControl": {"TractionControlGain": "6 (TCLA)", "TractionControlSlip": "6 (TCLO)"},
            "RearDiffSpec": {"Preload": "35 Nm"},
        },
    }
    snap_gtp = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "car": {"raw_car_path": "porsche963gtp", "name": "Porsche 963 GTP", "tank_capacity_liters": 89.0, "max_fuel_pct": 1.0, "effective_max_fuel_liters": 89.0},
        "track": {"track_id": "spa", "name": "Spa", "length_km": 7.004, "altitude_m": 410},
        "conditions": {"track_temp_c": 26.0, "wind_speed_kmh": 8.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 58.0, "measured_fuel_per_lap_liters": 4.04, "best_lap_seconds": 122.5},
        "live_controls": {},
        "raw_car_setup": gtp_setup,
        "baseline_car_setup": gtp_setup,
    }
    gtp_safe = engine.generate_plan(snap_gtp, DriverComfortProfile(balance_style="safe"))
    gtp_esp = engine.generate_plan(snap_gtp, DriverComfortProfile(balance_style="esports"))
    s_by = {i["id"]: i for i in gtp_safe["checklist"]}
    e_by = {i["id"]: i for i in gtp_esp["checklist"]}

    # Debe editar ArbAdj numerico, nunca "Conectado"
    assert s_by["front_arb"]["setup_path"] == ["Chassis", "Front", "ArbAdj"]
    assert int(e_by["front_arb"]["mock_apply_value"]) < int(s_by["front_arb"]["mock_apply_value"])
    assert int(e_by["rear_arb"]["mock_apply_value"]) > int(s_by["rear_arb"]["mock_apply_value"])
    # En PushrodLengthOffset, positivo SUBE la altura trasera (rake mayor en Esports que en Safe)
    assert float(e_by["rear_ride_height"]["mock_apply_value"].split()[0]) > float(s_by["rear_ride_height"]["mock_apply_value"].split()[0])
    assert "traction_control_2" in e_by

    # Verificar tope BoP 50% en Porsche 911 RSR en Le Mans (99.0 L * 0.50 = 49.5 L max)
    snap_rsr_bop = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "car": {
            "raw_car_path": "porsche991rsr",
            "name": "Porsche 911 RSR",
            "tank_capacity_liters": 99.0,
            "max_fuel_pct": 0.50,
            "effective_max_fuel_liters": 49.5,
        },
        "track": {"track_id": "lemans", "name": "Le Mans", "length_km": 13.626, "altitude_m": 65},
        "conditions": {"track_temp_c": 22.0, "wind_speed_kmh": 5.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 49.5, "measured_fuel_per_lap_liters": 7.14, "best_lap_seconds": 233.4},
        "live_controls": {},
        "raw_car_setup": {"UpdateCount": 1, "Chassis": {"Front": {"FuelLevel": "49.5 L"}}},
        "baseline_car_setup": {"UpdateCount": 1, "Chassis": {"Front": {"FuelLevel": "49.5 L"}}},
    }
    bop_plan = engine.generate_plan(
        snap_rsr_bop,
        DriverComfortProfile(balance_style="safe", race_minutes=45, use_official_race_duration=False),
    )
    assert bop_plan["fuel_plan"]["bop_limited"] is True
    assert bop_plan["fuel_plan"]["recommended_start_liters"] == 49.5
    assert bop_plan["fuel_plan"]["needs_pit_stop"] is True
    assert any(a["severity"] == "bop" for a in bop_plan["alerts"])


def test_all_real_ibt_combinations_safe_vs_esports_differentiation():
    """
    Si la carpeta de telemetrias reales del usuario esta presente, valida las 14 combinaciones reales carro+pista:
    - Presiones dentro de rangos legales reales (BMW M2 >= 200 kPa, LMP3 >= 186 kPa, Formula Vee <= 135 kPa, Ovalos asimetricos).
    - Diferenciacion real y profunda (al menos 5 parametros distintos) entre SAFE y ESPORTS en cada combinacion abierta.
    """
    import glob
    from ibt_analyzer import analyze_ibt_path
    from iracing_connector import IRacingConnector

    ibt_root = Path(r"c:\Users\santy\Downloads\setuponks archivos")
    if not ibt_root.exists():
        return

    conn = IRacingConnector()
    engine = SetupEngineerEngine()
    seen_combos = set()

    for ibt_file in sorted(glob.glob(str(ibt_root / "**" / "*.ibt"), recursive=True)):
        rep = analyze_ibt_path(ibt_file)
        if not rep.get("ok"):
            continue
        combo = (rep["car_path"], rep["track_name"])
        if combo in seen_combos:
            continue
        seen_combos.add(combo)

        snap = conn.load_ibt_into_simulator(rep)
        if snap.get("is_fixed_setup") or len(snap.get("raw_car_setup") or {}) <= 3:
            continue

        safe_plan = engine.generate_plan(
            snap,
            DriverComfortProfile(balance_style="safe", brake_stability="high_stability", kerb_absorption="normal"),
        )
        esp_plan = engine.generate_plan(
            snap,
            DriverComfortProfile(balance_style="esports", brake_stability="trail_rotation", kerb_absorption="stiff"),
        )

        s_map = {i["id"]: i["mock_apply_value"] for i in safe_plan["checklist"]}
        e_map = {i["id"]: i["mock_apply_value"] for i in esp_plan["checklist"]}

        diffs = [k for k in s_map if k in e_map and s_map[k] != e_map[k]]
        assert len(diffs) >= 5, f"Poca diferencia Safe vs Esports en {combo}: solo {diffs}"

        lf_p = float(s_map["pressure_leftfront"].split()[0])
        rf_p = float(s_map["pressure_rightfront"].split()[0])
        car_p = rep["car_path"]
        if snap["track"]["is_oval"]:
            assert rf_p >= lf_p + 27.0, f"Ovalo sin asimetria en {combo}: LF={lf_p}, RF={rf_p}"
        elif car_p == "bmwm2g87":
            assert lf_p >= 200.0
        elif car_p == "ligierjsp320":
            assert lf_p >= 186.0
        elif car_p == "porsche718gt4":
            assert lf_p >= 172.0
        elif car_p == "formulavee":
            assert 115.0 <= lf_p <= 132.0
        elif car_p == "raygr22":
            assert 122.0 <= lf_p <= 140.0

    assert len(seen_combos) >= 12


def test_garage61_cup_camber_tech_failure_and_asymmetric_perch_fix():
    """
    Reproduce las 2 capturas reales de Briseno en Porsche 992.2 Cup @ Nurburgring Combined con setup Garage 61:
    1) Caida trasera -4.1° (Izq) y -4.3° (Der) supera el limite legal de -4.0°: Setuponks debe marcar
       tech_inspection_passed=False aunque DriverSetupPassedTech aun sea 1 en YAML antes de pulsar Aplicar,
       y recomendar -3.9° (Esports/Neutro) o -3.8° (Safe) igualando ambos lados.
    2) Asiento delantero asimetrico (Izq 0.00 mm / Der -1.00 mm) jamas debe mostrar '0.00 mm -> 0.00 mm | Bajar +0.00 mm',
       sino mostrar 'Izq 0.00 mm / Der -1.00 mm' e indicar igualar ambos lados.
    3) Brake Bias en 992.2 Cup nunca baja de 48.0%.
    """
    from iracing_connector import inspect_car_setup_tech_and_heights

    engine = SetupEngineerEngine()
    g61_setup = {
        "UpdateCount": 14,
        "Tires": {
            "TireType": {"TireType": "Seco"},
            "LeftFront": {"StartingPressure": "159 kPa"},
            "RightFront": {"StartingPressure": "159 kPa"},
            "LeftRear": {"StartingPressure": "159 kPa"},
            "RightRear": {"StartingPressure": "159 kPa"},
        },
        "Chassis": {
            "Front": {"ArbSetting": 1, "ToeIn": "-2.6 mm", "FuelLevel": "56.0 L"},
            "LeftFront": {"RideHeight": "75.8 mm", "SpringPerchOffset": "0.00 mm", "Camber": "-4.4°"},
            "RightFront": {"RideHeight": "76.0 mm", "SpringPerchOffset": "-1.00 mm", "Camber": "-4.5°"},
            "LeftRear": {"RideHeight": "109.3 mm", "SpringPerchOffset": "-0.75 mm", "Camber": "-4.1°", "ToeIn": "+1.4 mm"},
            "RightRear": {"RideHeight": "109.3 mm", "SpringPerchOffset": "-0.75 mm", "Camber": "-4.3°", "ToeIn": "+1.4 mm"},
            "InCarDials": {"AbsSetting": "1 (ABS)", "TcSetting": "1 (TC)", "ThrottleSetting": "2 (ATH)", "BrakePressureBias": "48.7%"},
            "Rear": {"ArbSetting": 6, "WingAngle": 3},
        },
    }
    # Incluso con driver_passed_tech=1 (cuando iRacing bloquea Aplicar antes de refrescar YAML), el guardian de angulos lo detecta!
    tech_st = inspect_car_setup_tech_and_heights(g61_setup, driver_passed_tech=1)
    assert tech_st["cambers_deg"]["LeftRear"] == -4.1
    assert tech_st["cambers_deg"]["RightRear"] == -4.3

    snap = {
        "source": "iracing_live",
        "is_fixed_setup": False,
        "race_format": {"official_race_laps": 3, "official_race_minutes": 0.0, "has_official_race": True},
        "tech_state": tech_st,
        "car": {
            "raw_car_path": "porsche9922cup",
            "name": "Porsche 911 Cup (992.2)",
            "tank_capacity_liters": 110.0,
            "max_fuel_pct": 1.0,
            "effective_max_fuel_liters": 110.0,
            "driver_est_lap_s": 489.6,
        },
        "track": {"track_id": "nurburgring_combined", "name": "Gesamtstrecke 24h", "length_km": 25.378, "altitude_m": 620},
        "conditions": {"track_temp_c": 25.6, "wind_speed_kmh": 5.0, "track_wetness": 1},
        "telemetry": {"tires": {}, "fuel_level_liters": 56.0, "measured_fuel_per_lap_liters": 13.13},
        "live_controls": {},
        "raw_car_setup": g61_setup,
        "baseline_car_setup": g61_setup,
    }
    plan_esp = engine.generate_plan(snap, DriverComfortProfile(balance_style="esports", brake_stability="trail_rotation"))
    assert plan_esp["tech_inspection_passed"] is False
    assert plan_esp["comfort_score"] <= 42
    assert any(a["severity"] == "tech_error" and "caida trasera" in a["detail"].lower() for a in plan_esp["alerts"])

    by_id = {i["id"]: i for i in plan_esp["checklist"]}
    assert "rear_camber" in by_id
    assert by_id["rear_camber"]["priority"] == "critical"
    assert by_id["rear_camber"]["recommended_value"] == "-3.9°"
    assert "Izq -4.1° / Der -4.3°" in by_id["rear_camber"]["current_value"]

    assert "+0.00" not in by_id["front_ride_height"]["action_es"]
    assert "Izq 0.00 mm / Der -1.00 mm" in by_id["front_ride_height"]["current_value"]
    assert float(by_id["brake_bias"]["recommended_value"].replace("%", "")) >= 48.0


def test_repeated_live_apply_never_climbs_and_respect_sto_chassis():
    """
    Reproduce el bug reportado en v1.5.1 donde al pulsar Aplicar en iRacing los objetivos seguian subiendo sin fin:
    1) Simula _read_live_iracing() a lo largo de multiples clics de Aplicar (UpdateCount 1 -> 15, DriverSetupIsModified 0 -> 1,
       e incluso cambio de etiqueta a 'modificado a partir de nurburgring_combined') verificando que los objetivos
       permanecen 100% FIJOS y pasan a 'matched' al aplicarlos.
    2) Verifica que `respect_sto_chassis=True` (para .sto subidos) respeta el chasis y solo ajusta clima/gasolina.
    """
    import copy
    from iracing_connector import IRacingConnector

    live_setup = {
        "UpdateCount": 1,
        "Tires": {
            "TireType": {"TireType": "Seco"},
            "LeftFront": {"StartingPressure": "162 kPa"},
            "RightFront": {"StartingPressure": "162 kPa"},
            "LeftRear": {"StartingPressure": "162 kPa"},
            "RightRear": {"StartingPressure": "162 kPa"},
        },
        "Chassis": {
            "Front": {"ArbSetting": 2, "ToeIn": "-2.1 mm", "FuelLevel": "45.0 L"},
            "LeftFront": {"RideHeight": "76.2 mm", "SpringPerchOffset": "0.50 mm", "Camber": "-4.3°"},
            "RightFront": {"RideHeight": "76.2 mm", "SpringPerchOffset": "0.50 mm", "Camber": "-4.3°"},
            "LeftRear": {"RideHeight": "110.5 mm", "SpringPerchOffset": "-0.25 mm", "Camber": "-3.8°", "ToeIn": "+1.5 mm"},
            "RightRear": {"RideHeight": "110.5 mm", "SpringPerchOffset": "-0.25 mm", "Camber": "-3.8°", "ToeIn": "+1.5 mm"},
            "InCarDials": {"AbsSetting": "2 (ABS)", "TcSetting": "1 (TC)", "ThrottleSetting": "2 (ATH)", "BrakePressureBias": "50.0%"},
            "Rear": {"ArbSetting": 6, "WingAngle": 5},
        },
    }

    class FakeIRSDK:
        is_initialized = True
        is_connected = True
        _header = True
        _shared_mem = True

        def __init__(self):
            self.data = {
                "WeekendInfo": {
                    "TrackName": "nurburgring combined",
                    "TrackDisplayName": "Gesamtstrecke 24h",
                    "TrackType": "road course",
                    "TrackLength": "25.38 km",
                    "TrackAltitude": "620 m",
                    "TrackSurfaceTemp": "24.4 C",
                    "WeekendOptions": {"IsFixedSetup": 0},
                },
                "DriverInfo": {
                    "DriverCarIdx": 0,
                    "DriverSetupName": "idéntico a nurburgring_combined",
                    "DriverSetupIsModified": 0,
                    "DriverSetupLoadTypeName": "iracing",
                    "DriverSetupPassedTech": 1,
                    "DriverCarFuelMaxLtr": 110.0,
                    "DriverCarMaxFuelPct": 1.0,
                    "DriverCarEstLapTime": 489.6,
                    "Drivers": [{"CarIdx": 0, "CarPath": "porsche9922cup", "CarScreenName": "Porsche 911 Cup (992.2)"}],
                },
                "SessionInfo": {"Sessions": [{"SessionType": "Race", "SessionLaps": "3", "SessionTime": "unlimited"}]},
                "CarSetup": copy.deepcopy(live_setup),
                "TrackTempCrew": 24.4,
                "IsInGarage": 1,
            }

        def freeze_var_buffer_latest(self):
            pass

        def __getitem__(self, key):
            return self.data.get(key)

    conn = IRacingConnector()
    fake_ir = FakeIRSDK()
    conn._ir = fake_ir
    engine = SetupEngineerEngine()
    comfort = DriverComfortProfile(balance_style="esports", brake_stability="trail_rotation")

    snap0 = conn._read_live_iracing()
    assert snap0 is not None
    plan0 = engine.generate_plan(snap0, comfort)
    initial_targets = {i["id"]: i["recommended_value"] for i in plan0["checklist"]}

    # Simular que el piloto modifica uno por uno los parametros y pulsa Aplicar en cada paso
    for step_idx, item in enumerate(plan0["checklist"], start=2):
        # Aplicar valor recomendado en CarSetup real
        all_paths = [item["setup_path"]] + list(item.get("secondary_setup_paths") or [])
        for p in all_paths:
            node = fake_ir.data["CarSetup"]
            for seg in p[:-1]:
                node = node[seg]
            node[p[-1]] = item["mock_apply_value"]

        fake_ir.data["CarSetup"]["UpdateCount"] = step_idx
        fake_ir.data["DriverInfo"]["DriverSetupIsModified"] = 1
        fake_ir.data["DriverInfo"]["DriverSetupName"] = "modificado a partir de nurburgring_combined"

        snap_step = conn._read_live_iracing()
        assert snap_step is not None
        plan_step = engine.generate_plan(snap_step, comfort)
        curr_targets = {i["id"]: i["recommended_value"] for i in plan_step["checklist"]}

        # NINGUN valor objetivo puede cambiar ni subir infinitamente al pulsar Aplicar!
        assert curr_targets == initial_targets, f"Objetivo cambio tras Aplicar #{step_idx}: {curr_targets} vs {initial_targets}"

    final_snap = conn._read_live_iracing()
    assert final_snap is not None
    final_plan = engine.generate_plan(final_snap, comfort)
    assert final_plan["matched_count"] == final_plan["total_count"]
    assert final_plan["comfort_score"] == 100

    # Validar modo Carga Rapida `respect_sto_chassis=True`: respeta chasis (convergencias, barras, aleron) tal cual
    respect_comfort = DriverComfortProfile(balance_style="esports", respect_sto_chassis=True)
    plan_respect = engine.generate_plan(snap0, respect_comfort)
    by_resp = {i["id"]: i for i in plan_respect["checklist"]}
    for chassis_key in ("front_toe", "rear_toe", "front_arb", "rear_arb", "rear_wing", "brake_bias"):
        assert by_resp[chassis_key]["status"] == "matched", f"{chassis_key} no debio alterarse con respect_sto_chassis=True"


def test_window_focus_and_restore_default_state():
    r1 = client.post("/api/window-mode", json={"preference": "auto", "simulated_iracing_focus": True}).json()
    assert r1["window"]["target_view"] == "overlay"
    client.post("/api/window-mode", json={"preference": "auto", "simulated_iracing_focus": False})
    client.post("/api/comfort", json={"balance_style": "safe", "brake_stability": "high_stability", "use_official_race_duration": True})
    client.post("/api/mock", json={
        "car_path": "ferrari296gt3",
        "track_id": "spa",
        "track_temp_c": 39.5,
        "track_wetness": 1,
        "is_fixed_setup": False,
        "use_imperial_units": False,
        "reset_garage": True,
    })
