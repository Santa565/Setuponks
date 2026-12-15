"""Pruebas automatizadas del motor físico, adaptación climática, checklist en vivo y API de Setuponks."""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient
from main import app, manager


client = TestClient(app)


def test_hot_track_lowers_starting_pressures_and_alerts():
    # Ferrari 296 GT3 en Spa a 44°C de asfalto vs 20°C
    res_hot = client.post("/api/mock", json={
        "car_path": "ferrari296gt3",
        "track_id": "spa",
        "track_temp_c": 44.0,
        "track_wetness": 0,
        "is_fixed_setup": False,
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

    # En pista a 44°C la presión inicial recomendada debe ser menor que en pista fría a 18°C
    p_hot = int(hot_items["pressure_leftfront"]["mock_apply_value"].split()[0])
    p_cold = int(cold_items["pressure_leftfront"]["mock_apply_value"].split()[0])
    assert p_hot < p_cold
    assert p_hot >= 152  # Respeta mínimo legal del garaje GT3


def test_rain_switches_compound_softens_arbs_and_raises_wing():
    res = client.post("/api/mock", json={
        "car_path": "bmwm4gt3",
        "track_id": "monza",
        "track_temp_c": 21.0,
        "track_wetness": 5,
        "reset_garage": True,
    })
    assert res.status_code == 200
    plan = res.json()["plan"]
    items = {i["id"]: i for i in plan["checklist"]}
    assert items["tire_compound"]["recommended_value"] == "Wet"
    assert int(items["front_arb"]["mock_apply_value"]) <= 2
    assert int(items["rear_arb"]["mock_apply_value"]) <= 2
    assert any(a["severity"] == "rain" for a in plan["alerts"])


def test_apply_mock_garage_reaches_100_comfort_score():
    client.post("/api/mock", json={
        "car_path": "mx5 mx52016",
        "track_id": "okayama",
        "track_temp_c": 36.0,
        "track_wetness": 0,
        "reset_garage": True,
    })
    applied = client.post("/api/mock/apply", json={"item_id": "all"}).json()
    assert applied["plan"]["comfort_score"] == 100
    assert applied["plan"]["matched_count"] == applied["plan"]["total_count"]


def test_window_focus_auto_switches_between_dashboard_and_overlay():
    r1 = client.post("/api/window-mode", json={"preference": "auto", "simulated_iracing_focus": False}).json()
    assert r1["window"]["target_view"] == "dashboard"

    r2 = client.post("/api/window-mode", json={"preference": "auto", "simulated_iracing_focus": True}).json()
    assert r2["window"]["target_view"] == "overlay"

    # Restaurar
    client.post("/api/window-mode", json={"preference": "auto", "simulated_iracing_focus": False})


def test_driver_symptom_feedback_adjusts_balance_and_fixed_setup_filtering():
    base = client.post("/api/mock", json={
        "car_path": "porsche992gt3r",
        "track_id": "sebring",
        "track_temp_c": 31.0,
        "track_wetness": 0,
        "is_fixed_setup": False,
        "reset_garage": True,
    }).json()
    base_bb = float({i["id"]: i for i in base["plan"]["checklist"]}["brake_bias"]["mock_apply_value"].replace("%", ""))

    # Si el piloto reporta que se le va la cola frenando (entry_oversteer), el Brake Bias debe adelantarse
    with_sym = client.post("/api/comfort", json={"active_symptoms": ["entry_oversteer"]}).json()
    sym_bb = float({i["id"]: i for i in with_sym["plan"]["checklist"]}["brake_bias"]["mock_apply_value"].replace("%", ""))
    assert sym_bb > base_bb

    # Limpiar síntomas y probar modo Fixed Setup (solo controles permitidos en cabina)
    client.post("/api/comfort", json={"active_symptoms": []})
    fixed = client.post("/api/mock", json={"is_fixed_setup": True}).json()
    fixed_ids = {i["id"] for i in fixed["plan"]["checklist"]}
    assert "brake_bias" in fixed_ids
    assert "pressure_leftfront" not in fixed_ids

    # Restaurar estado inicial limpio para el usuario
    client.post("/api/mock", json={
        "car_path": "ferrari296gt3",
        "track_id": "spa",
        "track_temp_c": 39.5,
        "track_wetness": 0,
        "is_fixed_setup": False,
        "reset_garage": True,
    })

