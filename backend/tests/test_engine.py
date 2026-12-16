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


def test_window_focus_and_restore_default_state():
    r1 = client.post("/api/window-mode", json={"preference": "auto", "simulated_iracing_focus": True}).json()
    assert r1["window"]["target_view"] == "overlay"
    client.post("/api/window-mode", json={"preference": "auto", "simulated_iracing_focus": False})
    client.post("/api/comfort", json={"balance_style": "safe", "brake_stability": "high_stability"})
    client.post("/api/mock", json={
        "car_path": "ferrari296gt3",
        "track_id": "spa",
        "track_temp_c": 39.5,
        "track_wetness": 1,
        "is_fixed_setup": False,
        "use_imperial_units": False,
        "reset_garage": True,
    })
