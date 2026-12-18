"""
Servidor Backend de Setuponks v1.1.0 (FastAPI + WebSocket a 4 Hz).
Incluye:
- Conector Universal iRacing SDK (unidades Imperiales y Métricas + telemetría 60 Hz Blackbox)
- Auto-Inyección de archivos `.sto` a `Documents/iRacing/setups/<carro>/!_Setuponks/` + Bóveda
- Analizador Automático de Telemetría `.ibt` (local o archivo enviado por un amigo)
- Detector de foco Windows (`Alt+Tab` <-> `iRacingSim64DX11.exe`).
"""

from __future__ import annotations
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ibt_analyzer import analyze_ibt_path, analyze_uploaded_ibt_bytes, list_local_ibt_files
from iracing_connector import IRacingConnector
from knowledge_base import CAR_PROFILES, TRACK_PROFILES
from setup_engine import DriverComfortProfile, SetupEngineerEngine, SYMPTOM_CATALOG_ES
from sto_manager import StoVaultManager
from updater import ReleaseUpdater
from window_watcher import WindowFocusWatcher

APP_VERSION = "1.5.2"
TERMS_VERSION = "1.0"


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
    use_official_race_duration: Optional[bool] = None
    formation_lap: Optional[bool] = None
    respect_sto_chassis: Optional[bool] = None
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
    use_imperial_units: Optional[bool] = None
    force_mock: Optional[bool] = None
    reset_garage: Optional[bool] = None
    avg_fuel_per_lap_l: Optional[float] = None


class MockApplyPayload(BaseModel):
    item_id: Optional[str] = None


class WindowModePayload(BaseModel):
    preference: Optional[str] = None
    simulated_iracing_focus: Optional[bool] = None


class NotePayload(BaseModel):
    car_id: str
    track_id: str
    note: str


class SaveStoPayload(BaseModel):
    custom_label: Optional[str] = ""


class StoAutoTogglePayload(BaseModel):
    enabled: bool


class ActivateStoPayload(BaseModel):
    filename: str


class LocalIbtPayload(BaseModel):
    full_path: str
    apply_to_setup: bool = True


class DriverProfilePayload(BaseModel):
    name: str
    email: Optional[str] = ""
    accepted_terms: bool = True
    newsletter_opt_in: bool = True


class AppStateManager:
    def __init__(self) -> None:
        self.connector = IRacingConnector()
        self.engine = SetupEngineerEngine()
        self.watcher = WindowFocusWatcher()
        self.sto_vault = StoVaultManager()
        self.updater = ReleaseUpdater(APP_VERSION)
        self.comfort = DriverComfortProfile()
        self.driver_profile: Dict[str, Any] = {
            "name": "",
            "email": "",
            "accepted_terms": False,
            "accepted_terms_version": "",
            "newsletter_opt_in": True,
            "registered_at": "",
        }
        self.notes: Dict[str, str] = {}
        self.car_track_profiles: Dict[str, Dict[str, Any]] = {}
        self._last_seen_combo: str = ""
        self._combo_decisions: Dict[str, str] = {}
        self.last_ibt_report: Optional[Dict[str, Any]] = None
        self._load_persisted()

    def _load_persisted(self) -> None:
        if not DATA_FILE.exists():
            return
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            c = raw.get("comfort") or {}
            for k in ("balance_style", "kerb_absorption", "brake_stability", "session_goal", "race_minutes", "use_official_race_duration", "formation_lap", "respect_sto_chassis"):
                if k in c:
                    setattr(self.comfort, k, c[k])
            if "auto_inject_sto" in raw:
                self.sto_vault.auto_inject_enabled = bool(raw["auto_inject_sto"])
            if isinstance(raw.get("driver_profile"), dict):
                self.driver_profile.update(raw["driver_profile"])
            if isinstance(raw.get("car_track_profiles"), dict):
                self.car_track_profiles = dict(raw["car_track_profiles"])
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
                    "use_official_race_duration": self.comfort.use_official_race_duration,
                    "formation_lap": self.comfort.formation_lap,
                    "respect_sto_chassis": self.comfort.respect_sto_chassis,
                },
                "auto_inject_sto": self.sto_vault.auto_inject_enabled,
                "driver_profile": self.driver_profile,
                "car_track_profiles": self.car_track_profiles,
                "notes": self.notes,
            }
            DATA_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def _resolve_saved_combo_entry(self, car_id: str, car_path: str, track_id: str) -> Optional[Dict[str, Any]]:
        combo_key = f"{car_id}::{track_id}"
        saved = self.car_track_profiles.get(combo_key)
        if saved:
            return saved
        # También detectar si existe un .sto guardado en la bóveda para exactamente este carro y circuito
        vault_match = self.sto_vault.find_best_vault_entry(
            car_path=car_path,
            track_id=track_id,
            track_temp_c=26.0,
            track_wetness=1,
            balance_style=self.comfort.balance_style,
            require_same_track=True,
        )
        if vault_match:
            return {
                "car_id": car_id,
                "raw_car_path": car_path,
                "track_id": track_id,
                "track_name": vault_match.get("track_name", track_id),
                "balance_style": vault_match.get("balance_style", "safe"),
                "kerb_absorption": self.comfort.kerb_absorption,
                "brake_stability": self.comfort.brake_stability,
                "session_goal": self.comfort.session_goal,
                "race_minutes": self.comfort.race_minutes,
                "formation_lap": self.comfort.formation_lap,
                "active_symptoms": [],
                "saved_track_temp_c": vault_match.get("track_temp_c", 26.0),
                "saved_is_wet": bool(vault_match.get("is_wet", False)),
                "sto_filename": vault_match.get("filename", ""),
                "saved_at": vault_match.get("saved_at", ""),
            }
        return None

    def save_current_combo_profile(self, custom_label: str = "") -> Dict[str, Any]:
        snap = self.connector.get_session_snapshot()
        car_id = snap["car"]["car_id"]
        car_path = snap["car"]["raw_car_path"]
        track_id = snap["track"]["track_id"]
        combo_key = f"{car_id}::{track_id}"

        sto_res = self.sto_vault.save_current_iracing_setup(
            car_path=car_path,
            track_id=track_id,
            track_name=snap["track"]["name"],
            track_temp_c=snap["conditions"]["track_temp_c"],
            track_wetness=snap["conditions"]["track_wetness"],
            balance_style=self.comfort.balance_style,
            custom_label=custom_label,
        )
        sto_filename = sto_res.get("filename", "") if sto_res.get("ok") else (
            self.car_track_profiles.get(combo_key, {}).get("sto_filename", "")
        )

        entry = {
            "car_id": car_id,
            "car_name": snap["car"]["name"],
            "raw_car_path": car_path,
            "track_id": track_id,
            "track_name": snap["track"]["name"],
            "balance_style": self.comfort.balance_style,
            "kerb_absorption": self.comfort.kerb_absorption,
            "brake_stability": self.comfort.brake_stability,
            "session_goal": self.comfort.session_goal,
            "race_minutes": self.comfort.race_minutes,
            "use_official_race_duration": self.comfort.use_official_race_duration,
            "formation_lap": self.comfort.formation_lap,
            "active_symptoms": list(self.comfort.active_symptoms),
            "saved_track_temp_c": snap["conditions"]["track_temp_c"],
            "saved_is_wet": snap["conditions"]["track_wetness"] >= 4,
            "sto_filename": sto_filename,
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self.car_track_profiles[combo_key] = entry
        self._combo_decisions[combo_key] = "loaded_saved"
        self.save_persisted()

        if sto_res.get("ok"):
            msg = f"Preferencias y archivo {sto_filename} guardados para este carro y pista."
        else:
            msg = "Preferencias y ajustes de este carro y pista guardados para tus próximas sesiones."
        return {"ok": True, "message": msg, "sto_saved": bool(sto_res.get("ok")), "entry": entry}

    def apply_saved_combo(self) -> Dict[str, Any]:
        snap = self.connector.get_session_snapshot()
        car_id = snap["car"]["car_id"]
        car_path = snap["car"]["raw_car_path"]
        track_id = snap["track"]["track_id"]
        combo_key = f"{car_id}::{track_id}"
        saved = self._resolve_saved_combo_entry(car_id, car_path, track_id)
        if not saved:
            return {"ok": False, "message": "No hay configuración previa guardada para este carro y pista."}

        for k in ("balance_style", "kerb_absorption", "brake_stability", "session_goal", "race_minutes", "use_official_race_duration", "formation_lap"):
            if k in saved and saved[k] is not None:
                setattr(self.comfort, k, saved[k])
        self.comfort.active_symptoms = list(saved.get("active_symptoms") or [])

        injected = self.sto_vault.force_inject_saved_combo_sto(
            car_path=car_path,
            track_id=track_id,
            track_temp_c=snap["conditions"]["track_temp_c"],
            track_wetness=snap["conditions"]["track_wetness"],
            balance_style=self.comfort.balance_style,
            preferred_filename=str(saved.get("sto_filename") or ""),
        )
        self._combo_decisions[combo_key] = "loaded_saved"
        self.save_persisted()
        msg = (
            f"Setup anterior cargado e instalado en My Setups ({injected['filename']})."
            if injected and injected.get("ok")
            else "Tus opciones y ajustes guardados para este carro y pista fueron restaurados."
        )
        return {"ok": True, "message": msg}

    def adapt_new_combo(self) -> Dict[str, Any]:
        snap = self.connector.get_session_snapshot()
        combo_key = f"{snap['car']['car_id']}::{snap['track']['track_id']}"
        self.comfort.active_symptoms = []
        self._combo_decisions[combo_key] = "new_adapted"
        return {"ok": True, "message": "Calculando setup nuevo adaptado a las condiciones actuales de pista."}

    def apply_ibt_report(self, report: Dict[str, Any], apply_to_setup: bool = True) -> None:
        clean_rep = {k: v for k, v in report.items() if k != "raw_car_setup"}
        self.last_ibt_report = clean_rep
        if apply_to_setup and report.get("ok"):
            detected = list(report.get("detected_symptoms") or [])
            self.comfort.active_symptoms = detected
            # Si no estamos conectados en vivo a iRacing, cargamos también el carro/pista/setup del .ibt en el simulador
            snap = self.connector.get_session_snapshot()
            if snap.get("source") == "simulator":
                self.connector.load_ibt_into_simulator(report)

    def build_full_payload(self) -> Dict[str, Any]:
        snapshot = self.connector.get_session_snapshot()
        car_path = snapshot["car"]["raw_car_path"]
        car_id = snapshot["car"]["car_id"]
        track_id = snapshot["track"]["track_id"]
        combo_key = f"{car_id}::{track_id}"

        saved_entry = self._resolve_saved_combo_entry(car_id, car_path, track_id)

        # Cuando cambia el Carro o el Circuito activo:
        if combo_key != self._last_seen_combo:
            self._last_seen_combo = combo_key
            if saved_entry is not None:
                # Preguntar siempre primero si desea instalar su setup previo o adaptar uno nuevo
                self._combo_decisions[combo_key] = "pending_choice"
                self.comfort.active_symptoms = []
            else:
                self.comfort.active_symptoms = []
                self._combo_decisions.pop(combo_key, None)

        decision = self._combo_decisions.get(combo_key, "pending_choice" if saved_entry else "none")

        # Solo auto-inyectar en silencio si NO está pendiente de respuesta del usuario
        if decision != "pending_choice" and (snapshot["source"] == "iracing_live" or self.sto_vault.auto_inject_enabled):
            if decision != "new_adapted":
                self.sto_vault.maybe_auto_inject_for_session(
                    car_path=car_path,
                    track_id=track_id,
                    track_temp_c=snapshot["conditions"]["track_temp_c"],
                    track_wetness=snapshot["conditions"]["track_wetness"],
                    balance_style=self.comfort.balance_style,
                )

        plan = self.engine.generate_plan(snapshot, self.comfort)
        win = self.watcher.get_window_state()
        sto_status = self.sto_vault.list_car_sto_status(car_path, track_id)

        clean_session = {
            k: v for k, v in snapshot.items()
            if k not in ("raw_car_setup", "baseline_car_setup")
        }
        clean_session["force_mock"] = self.connector.force_mock

        return {
            "session": clean_session,
            "comfort": self.comfort.to_dict(),
            "saved_combo": {
                "exists": saved_entry is not None,
                "decision": decision,
                "profile": saved_entry,
            },
            "driver_profile": self.driver_profile,
            "update_info": self.updater._cached_info,
            "plan": plan,
            "window": win,
            "sto_status": sto_status,
            "telemetry_ibt": {
                "local_files": list_local_ibt_files(8),
                "last_report": self.last_ibt_report,
            },
            "note": self.notes.get(combo_key, ""),
        }


manager = AppStateManager()

app = FastAPI(
    title="Setuponks API",
    description="Ingeniero de Pista en Tiempo Real para iRacing",
    version=APP_VERSION,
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
        "version": APP_VERSION,
        "ui_mounted": (FRONTEND_DIST / "index.html").exists(),
    }


@app.post("/api/profile")
def update_driver_profile(payload: DriverProfilePayload) -> Dict[str, Any]:
    manager.driver_profile = {
        "name": payload.name.strip()[:60],
        "email": (payload.email or "").strip()[:120],
        "accepted_terms": bool(payload.accepted_terms),
        "accepted_terms_version": TERMS_VERSION if payload.accepted_terms else "",
        "newsletter_opt_in": bool(payload.newsletter_opt_in),
        "registered_at": manager.driver_profile.get("registered_at") or datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    manager.save_persisted()
    return manager.build_full_payload()


@app.get("/api/updates/check")
def check_updates(force: bool = Query(False)) -> Dict[str, Any]:
    return manager.updater.check_for_updates(force=force)


@app.post("/api/updates/download")
def download_update(launch: bool = Query(True)) -> Dict[str, Any]:
    return manager.updater.download_and_launch_update(launch_installer=launch)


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
        for key, c in CAR_PROFILES.items()
        if key == c.car_id
    ]
    tracks = [
        {
            "track_id": t.track_id,
            "name": t.name,
            "length_km": t.length_km,
            "downforce_level": t.downforce_level,
            "altitude_m": t.altitude_m,
            "is_oval": bool(getattr(t, "is_oval", False)),
        }
        for key, t in TRACK_PROFILES.items()
        if key == t.track_id
    ]
    symptoms = [{"id": sid, **meta} for sid, meta in SYMPTOM_CATALOG_ES.items()]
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
    # Si el usuario ya había cargado o guardado un perfil para este Carro + Circuito, mantenerlo sincronizado
    snap = manager.connector.get_session_snapshot()
    combo_key = f"{snap['car']['car_id']}::{snap['track']['track_id']}"
    if combo_key in manager.car_track_profiles and manager._combo_decisions.get(combo_key) == "loaded_saved":
        saved = manager.car_track_profiles[combo_key]
        for k in ("balance_style", "kerb_absorption", "brake_stability", "session_goal", "race_minutes", "use_official_race_duration", "formation_lap"):
            saved[k] = getattr(manager.comfort, k)
        saved["active_symptoms"] = list(manager.comfort.active_symptoms)
    manager.save_persisted()
    return manager.build_full_payload()


@app.post("/api/combo/save")
def save_combo_endpoint(payload: SaveStoPayload) -> Dict[str, Any]:
    res = manager.save_current_combo_profile(custom_label=payload.custom_label or "")
    return {"result": res, "state": manager.build_full_payload()}


@app.post("/api/combo/apply-saved")
def apply_saved_combo_endpoint() -> Dict[str, Any]:
    res = manager.apply_saved_combo()
    return {"result": res, "state": manager.build_full_payload()}


@app.post("/api/combo/adapt-new")
def adapt_new_combo_endpoint() -> Dict[str, Any]:
    res = manager.adapt_new_combo()
    return {"result": res, "state": manager.build_full_payload()}


@app.post("/api/garage/reanchor")
def reanchor_baseline() -> Dict[str, Any]:
    manager.connector.reset_live_baseline_to_current()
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
                for sec_path in item.get("secondary_setup_paths") or []:
                    if sec_path:
                        manager.connector.apply_mock_garage_value(sec_path, str(val))

    return manager.build_full_payload()


@app.post("/api/sto/toggle-auto")
def toggle_sto_auto(payload: StoAutoTogglePayload) -> Dict[str, Any]:
    manager.sto_vault.auto_inject_enabled = payload.enabled
    manager.save_persisted()
    return manager.build_full_payload()


@app.post("/api/sto/save-current")
def save_current_sto(payload: SaveStoPayload) -> Dict[str, Any]:
    snap = manager.connector.get_session_snapshot()
    res = manager.sto_vault.save_current_iracing_setup(
        car_path=snap["car"]["raw_car_path"],
        track_id=snap["track"]["track_id"],
        track_name=snap["track"]["name"],
        track_temp_c=snap["conditions"]["track_temp_c"],
        track_wetness=snap["conditions"]["track_wetness"],
        balance_style=manager.comfort.balance_style,
        custom_label=payload.custom_label or "",
    )
    return {"result": res, "state": manager.build_full_payload()}


@app.post("/api/sto/upload")
async def upload_external_sto(
    request: Request,
    filename: str = Query("setup.sto"),
) -> Dict[str, Any]:
    body = await request.body()
    snap = manager.connector.get_session_snapshot()
    res = manager.sto_vault.import_external_sto(
        file_bytes=body,
        original_filename=filename,
        car_path=snap["car"]["raw_car_path"],
        track_id=snap["track"]["track_id"],
        track_name=snap["track"]["name"],
        track_temp_c=snap["conditions"]["track_temp_c"],
        track_wetness=snap["conditions"]["track_wetness"],
        balance_style=manager.comfort.balance_style,
    )
    return {"result": res, "state": manager.build_full_payload()}


@app.post("/api/sto/activate")
def activate_sto_for_race(payload: ActivateStoPayload) -> Dict[str, Any]:
    snap = manager.connector.get_session_snapshot()
    res = manager.sto_vault.activate_existing_sto_for_race(
        car_path=snap["car"]["raw_car_path"],
        track_id=snap["track"]["track_id"],
        source_filename=payload.filename,
    )
    return {"result": res, "state": manager.build_full_payload()}


@app.post("/api/sto/open-folder")
def open_sto_folder() -> Dict[str, Any]:
    snap = manager.connector.get_session_snapshot()
    res = manager.sto_vault.open_car_setuponks_folder(snap["car"]["raw_car_path"])
    return {"result": res}


@app.post("/api/ibt/analyze-local")
def analyze_local_ibt(payload: LocalIbtPayload) -> Dict[str, Any]:
    report = analyze_ibt_path(payload.full_path)
    if report.get("ok"):
        manager.apply_ibt_report(report, payload.apply_to_setup)
    return {"report": {k: v for k, v in report.items() if k != "raw_car_setup"}, "state": manager.build_full_payload()}


@app.post("/api/ibt/upload")
async def upload_ibt_file(
    request: Request,
    filename: str = Query("telemetria.ibt"),
    apply_to_setup: bool = Query(True),
) -> Dict[str, Any]:
    body = await request.body()
    report = analyze_uploaded_ibt_bytes(body, filename)
    if report.get("ok"):
        manager.apply_ibt_report(report, apply_to_setup)
    return {"report": {k: v for k, v in report.items() if k != "raw_car_setup"}, "state": manager.build_full_payload()}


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
            await asyncio.sleep(0.25)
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
