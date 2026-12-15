"""
Servidor Backend de Setuponks (FastAPI + WebSocket a 4 Hz).
Coordina:
- Conector iRacing SDK / Simulador Interactivo
- Motor de Ingeniería Física y Comodidad del Piloto
- Detector de foco de ventana Windows (`Alt+Tab` <-> `iRacingSim64DX11.exe`)
- Persistencia local del perfil de conducción y notas por carro/pista.
"""

from __future__ import annotations
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Evitar crash de Uvicorn en Windows cuando se compila con PyInstaller --noconsole (stdout/stderr son None)
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from iracing_connector import IRacingConnector
from knowledge_base import CAR_PROFILES, TRACK_PROFILES
from setup_engine import DriverComfortProfile, SetupEngineerEngine, SYMPTOM_CATALOG_ES
from window_watcher import WindowFocusWatcher


def _resolve_data_file() -> Path:
    if getattr(sys, "frozen", False):
        appdata = os.environ.get("APPDATA")
        base_dir = Path(appdata) / "Setuponks" if appdata else Path.home() / ".setuponks"
        base_dir.mkdir(parents=True, exist_ok=True)
        return base_dir / "user_data.json"
    return Path(__file__).parent / "user_data.json"


def _resolve_frontend_dist() -> Path:
    candidates = []
    env_dir = os.environ.get("SETUPONKS_STATIC_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        # Estructura en Electron empaquetado: resources/backend/setuponks-backend.exe -> resources/web
        candidates.append(exe_dir.parent / "web")
        candidates.append(exe_dir / "web")
    candidates.append(Path(__file__).resolve().parent.parent / "frontend" / "dist")

    for c in candidates:
        if (c / "index.html").exists():
            return c
    return candidates[-1]


DATA_FILE = _resolve_data_file()
FRONTEND_DIST = _resolve_frontend_dist()


class ComfortUpdatePayload(BaseModel):
    balance_style: Optional[str] = None
    kerb_absorption: Optional[str] = None
    brake_stability: Optional[str] = None
    session_goal: Optional[str] = None
    race_minutes: Optional[int] = None
    formation_lap: Optional[bool] = None
    active_symptoms: Optional[List[str]] = None


class MockScenarioPayload(BaseModel):
    car_path: Optional[str] = None
    track_id: Optional[str] = None
    track_temp_c: Optional[float] = None
    air_temp_c: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    wind_dir_deg: Optional[int] = None
    humidity_pct: Optional[int] = None
    track_wetness: Optional[int] = None
    is_fixed_setup: Optional[bool] = None
    force_mock: Optional[bool] = None
    reset_garage: Optional[bool] = None
    avg_fuel_per_lap_l: Optional[float] = None


class MockApplyPayload(BaseModel):
    item_id: Optional[str] = None  # Si es "all", aplica todos los recomendados en el simulador


class WindowModePayload(BaseModel):
    preference: Optional[str] = None  # "auto" | "dashboard" | "overlay"
    simulated_iracing_focus: Optional[bool] = None


class NotePayload(BaseModel):
    car_id: str
    track_id: str
    note: str


class AppStateManager:
    def __init__(self) -> None:
        self.connector = IRacingConnector()
        self.engine = SetupEngineerEngine()
        self.watcher = WindowFocusWatcher()
        self.comfort = DriverComfortProfile()
        self.notes: Dict[str, str] = {}
        self._load_persisted()

    def _load_persisted(self) -> None:
        if not DATA_FILE.exists():
            return
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            c = raw.get("comfort") or {}
            for k in ("balance_style", "kerb_absorption", "brake_stability", "session_goal", "race_minutes", "formation_lap"):
                if k in c:
                    setattr(self.comfort, k, c[k])
            self.notes = dict(raw.get("notes") or {})
        except Exception:
            pass

    def save_persisted(self) -> None:
        try:
            payload = {
                "comfort": {
                    "balance_style": self.comfort.balance_style,
                    "kerb_absorption": self.comfort.kerb_absorption,
                    "brake_stability": self.comfort.brake_stability,
                    "session_goal": self.comfort.session_goal,
                    "race_minutes": self.comfort.race_minutes,
                    "formation_lap": self.comfort.formation_lap,
                },
                "notes": self.notes,
            }
            DATA_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def build_full_payload(self) -> Dict[str, Any]:
        snapshot = self.connector.get_session_snapshot()
        plan = self.engine.generate_plan(snapshot, self.comfort)
        win = self.watcher.get_window_state()

        car_id = snapshot["car"]["car_id"]
        track_id = snapshot["track"]["track_id"]
        note_key = f"{car_id}::{track_id}"

        # No enviamos el árbol crudo completo si no hace falta para mantener el WS ultraligero
        clean_session = {k: v for k, v in snapshot.items() if k != "raw_car_setup"}
        clean_session["force_mock"] = self.connector.force_mock

        return {
            "session": clean_session,
            "comfort": self.comfort.to_dict(),
            "plan": plan,
            "window": win,
            "note": self.notes.get(note_key, ""),
        }


manager = AppStateManager()

app = FastAPI(
    title="Setuponks API",
    description="Ingeniero de Pista Inteligente en Tiempo Real para iRacing",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def get_health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "setuponks-backend",
        "version": "1.0.1",
        "ui_mounted": (FRONTEND_DIST / "index.html").exists(),
    }


@app.get("/api/catalog")
def get_catalog() -> Dict[str, Any]:
    cars = [
        {
            "car_id": c.car_id,
            "name": c.name,
            "category": c.category,
            "has_aero": c.has_aero,
            "has_abs": c.has_abs,
            "has_tc": c.has_tc,
        }
        for c in CAR_PROFILES.values()
    ]
    tracks = [
        {
            "track_id": t.track_id,
            "name": t.name,
            "length_km": t.length_km,
            "downforce_level": t.downforce_level,
            "altitude_m": t.altitude_m,
        }
        for t in TRACK_PROFILES.values()
    ]
    symptoms = [
        {"id": sid, **meta}
        for sid, meta in SYMPTOM_CATALOG_ES.items()
    ]
    return {"cars": cars, "tracks": tracks, "symptoms": symptoms}


@app.get("/api/state")
def get_state() -> Dict[str, Any]:
    return manager.build_full_payload()


@app.post("/api/comfort")
def update_comfort(payload: ComfortUpdatePayload) -> Dict[str, Any]:
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        if hasattr(manager.comfort, k):
            setattr(manager.comfort, k, v)
    manager.save_persisted()
    return manager.build_full_payload()


@app.post("/api/mock")
def update_mock(payload: MockScenarioPayload) -> Dict[str, Any]:
    patch = payload.model_dump(exclude_none=True)
    manager.connector.update_mock_scenario(patch)
    return manager.build_full_payload()


@app.post("/api/mock/apply")
def apply_in_mock_garage(payload: MockApplyPayload) -> Dict[str, Any]:
    snapshot = manager.connector.get_session_snapshot()
    plan = manager.engine.generate_plan(snapshot, manager.comfort)
    target_id = payload.item_id or "all"

    for item in plan["checklist"]:
        if target_id == "all" or item["id"] == target_id:
            path = item.get("setup_path") or []
            val = item.get("mock_apply_value") or item.get("recommended_value")
            if path and val is not None:
                manager.connector.apply_mock_garage_value(path, str(val))

    return manager.build_full_payload()


@app.post("/api/window-mode")
def update_window_mode(payload: WindowModePayload) -> Dict[str, Any]:
    if payload.preference in ("auto", "dashboard", "overlay"):
        manager.watcher.window_mode_preference = payload.preference
    if payload.simulated_iracing_focus is not None:
        manager.watcher.simulated_iracing_focus = payload.simulated_iracing_focus
    return manager.build_full_payload()


@app.post("/api/notes")
def save_note(payload: NotePayload) -> Dict[str, Any]:
    key = f"{payload.car_id}::{payload.track_id}"
    manager.notes[key] = payload.note.strip()
    manager.save_persisted()
    return {"ok": True, "note": manager.notes[key]}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    try:
        while True:
            state = manager.build_full_payload()
            await ws.send_json(state)
            await asyncio.sleep(0.25)  # 4 Hz: respuesta inmediata con 0 impacto en FPS de iRacing
    except WebSocketDisconnect:
        return
    except Exception:
        return


if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    is_frozen = getattr(sys, "frozen", False)
    port = int(os.environ.get("SETUPONKS_PORT", "8765"))
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port,
        reload=False,
        log_config=None if is_frozen else uvicorn.config.LOGGING_CONFIG,
    )
