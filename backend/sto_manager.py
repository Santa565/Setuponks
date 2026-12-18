"""
Gestor de archivos .sto en la carpeta oficial de iRacing (`Documents/iRacing/setups/<car_path>/`)
y Bóveda Inteligente de Setups de Setuponks.

Funciones clave:
1. Auto-Inyección: cuando el piloto entra a una sesión (carro + pista + temperatura + lluvia),
   busca el mejor archivo .sto disponible en la Bóveda (o setups locales) y lo copia automáticamente a:
   `Documents/iRacing/setups/<car_path>/!_Setuponks/Setuponks_<pista>_Recomendado.sto`
   para que aparezca de PRIMERO en la pestaña 'My Setups' del garaje de iRacing.
2. Captura en 1 clic desde `-Current-`: iRacing guarda siempre el setup activo encriptado en
   `Documents/iRacing/setups/<car_path>/-Current-`. Setuponks permite guardarlo como `.sto` válido
   para esa pista y clima tanto en el juego como en la Bóveda para futuras carreras o compartirlo.
"""

from __future__ import annotations
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


def get_iracing_setups_root() -> Path:
    return Path(os.path.expanduser("~")) / "Documents" / "iRacing" / "setups"


def get_vault_root() -> Path:
    if getattr(sys, "frozen", False):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) / "Setuponks" if appdata else Path.home() / ".setuponks"
    else:
        base = Path(__file__).resolve().parent / "vault_data"
    vault = base / "sto_vault"
    vault.mkdir(parents=True, exist_ok=True)
    return vault


def sanitize_filename(text: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_\-]+", "_", (text or "").strip())
    return clean.strip("_") or "setup"


class StoVaultManager:
    def __init__(self) -> None:
        self.auto_inject_enabled: bool = True
        self._last_injected_signature: str = ""
        self.last_inject_result: Optional[Dict[str, Any]] = None
        self._seed_bundled_presets()

    def _seed_bundled_presets(self) -> None:
        """Importa automaticamente cualquier setup .sto pre-incluido en `preset_stos/<car_path>/`."""
        candidates = [Path(__file__).resolve().parent / "preset_stos"]
        if getattr(sys, "frozen", False):
            exe_dir = Path(sys.executable).resolve().parent
            candidates.append(exe_dir / "preset_stos")
            candidates.append(exe_dir.parent / "preset_stos")
        preset_root = next((c for c in candidates if c.exists() and c.is_dir()), None)
        if not preset_root:
            return
        entries = self._load_index()
        changed = False
        for car_sub in preset_root.iterdir():
            if not car_sub.is_dir():
                continue
            car_path = car_sub.name
            vault_car_dir = get_vault_root() / sanitize_filename(car_path)
            vault_car_dir.mkdir(parents=True, exist_ok=True)
            for sto_file in car_sub.glob("*.sto"):
                if any(e.get("car_path") == car_path and e.get("filename") == sto_file.name for e in entries):
                    continue
                dest_v = vault_car_dir / sto_file.name
                try:
                    shutil.copy2(sto_file, dest_v)
                    low = sto_file.stem.lower()
                    b_style = "esports" if "esport" in low else ("safe" if "seguro" in low or "safe" in low else "balanced")
                    t_id = sto_file.stem.split("_")[1].lower() if "_" in sto_file.stem else "track"
                    entries.append({
                        "car_path": car_path,
                        "track_id": t_id,
                        "track_name": t_id,
                        "track_temp_c": 26.0,
                        "is_wet": "wet" in low or "lluvia" in low,
                        "balance_style": b_style,
                        "filename": sto_file.name,
                        "vault_path": str(dest_v),
                        "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    })
                    changed = True
                except OSError:
                    pass
        if changed:
            self._save_index(entries)

    def _index_file(self) -> Path:
        return get_vault_root() / "vault_index.json"

    def _load_index(self) -> List[Dict[str, Any]]:
        idx = self._index_file()
        if not idx.exists():
            return []
        try:
            return list(json.loads(idx.read_text(encoding="utf-8")))
        except Exception:
            return []

    def _save_index(self, entries: List[Dict[str, Any]]) -> None:
        self._index_file().write_text(
            json.dumps(entries, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def list_car_sto_status(self, car_path: str, track_id: str) -> Dict[str, Any]:
        car_folder = get_iracing_setups_root() / car_path if car_path else None
        has_current_file = bool(car_folder and (car_folder / "-Current-").exists())
        setuponks_dir = car_folder / "!_Setuponks" if car_folder else None

        injected_files: List[str] = []
        if setuponks_dir and setuponks_dir.exists():
            injected_files = sorted([p.name for p in setuponks_dir.glob("*.sto")])

        vault_entries = [
            e for e in self._load_index()
            if e.get("car_path") == car_path
        ]

        return {
            "auto_inject_enabled": self.auto_inject_enabled,
            "iracing_car_folder": str(car_folder) if car_folder else "",
            "iracing_folder_exists": bool(car_folder and car_folder.exists()),
            "has_iracing_current_file": has_current_file,
            "setuponks_subfolder": "!_Setuponks",
            "injected_files": injected_files,
            "vault_count_for_car": len(vault_entries),
            "vault_entries_for_car": vault_entries[:15],
            "last_inject": self.last_inject_result,
        }

    def save_current_iracing_setup(
        self,
        car_path: str,
        track_id: str,
        track_name: str,
        track_temp_c: float,
        track_wetness: int,
        balance_style: str,
        custom_label: str = "",
    ) -> Dict[str, Any]:
        """
        Toma el archivo encriptado real `-Current-` generado por iRacing para este carro y lo guarda
        como un `.sto` listo en `Documents/iRacing/setups/<car_path>/!_Setuponks/` y en la Bóveda.
        """
        car_dir = get_iracing_setups_root() / car_path
        current_file = car_dir / "-Current-"
        if not current_file.exists():
            # Buscar si hay algún .sto existente en la carpeta del carro como respaldo
            existing_stos = list(car_dir.rglob("*.sto")) if car_dir.exists() else []
            if not existing_stos:
                return {
                    "ok": False,
                    "message": (
                        f"No se encontró el archivo '-Current-' en {car_dir}. "
                        "Entra primero al garaje de iRacing con este carro para que el juego lo genere."
                    ),
                }
            source_binary = existing_stos[0]
        else:
            source_binary = current_file

        cond_tag = "Wet" if track_wetness >= 4 else f"{int(round(track_temp_c))}C"
        style_map = {"safe": "SEGURO", "balanced": "BALANCEADO", "agile": "ESPORTS", "esports": "ESPORTS"}
        style_tag = style_map.get(balance_style, "SEGURO")
        track_slug = sanitize_filename(track_id or track_name)[:22]
        extra = f"_{sanitize_filename(custom_label)[:16]}" if custom_label else ""
        sto_filename = f"Setuponks_{track_slug}_{cond_tag}_{style_tag}{extra}.sto"

        # 1. Copiar directamente a la carpeta del juego para que salga primero en My Setups
        target_game_dir = car_dir / "!_Setuponks"
        target_game_dir.mkdir(parents=True, exist_ok=True)
        target_game_path = target_game_dir / sto_filename
        shutil.copy2(source_binary, target_game_path)

        # 2. Guardar copia en la Bóveda de Setuponks con sus metadatos climáticos
        vault_car_dir = get_vault_root() / sanitize_filename(car_path)
        vault_car_dir.mkdir(parents=True, exist_ok=True)
        vault_file_path = vault_car_dir / sto_filename
        shutil.copy2(source_binary, vault_file_path)

        entries = self._load_index()
        entries = [e for e in entries if not (e.get("car_path") == car_path and e.get("filename") == sto_filename)]
        entry = {
            "car_path": car_path,
            "track_id": track_id,
            "track_name": track_name,
            "track_temp_c": round(track_temp_c, 1),
            "is_wet": track_wetness >= 4,
            "balance_style": balance_style,
            "filename": sto_filename,
            "vault_path": str(vault_file_path),
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        entries.insert(0, entry)
        self._save_index(entries)

        self.last_inject_result = {
            "ok": True,
            "filename": sto_filename,
            "game_relative_path": f"!_Setuponks/{sto_filename}",
            "full_path": str(target_game_path),
            "reason": "Guardado directamente en tu carpeta My Setups de iRacing y en la Bóveda.",
        }
        return {
            "ok": True,
            "filename": sto_filename,
            "full_path": str(target_game_path),
            "message": f"Setup guardado en My Setups -> !_Setuponks -> {sto_filename}",
        }

    def import_external_sto(
        self,
        file_bytes: bytes,
        original_filename: str,
        car_path: str,
        track_id: str,
        track_name: str,
        track_temp_c: float,
        track_wetness: int,
        balance_style: str,
    ) -> Dict[str, Any]:
        """Importa un archivo .sto externo (ej. enviado por un amigo) a la Bóveda y lo sube al juego."""
        if len(file_bytes) < 32:
            return {"ok": False, "message": "El archivo .sto parece vacío o inválido."}

        base_name = sanitize_filename(Path(original_filename).stem)
        if not base_name.lower().startswith("setuponks"):
            base_name = f"Setuponks_{sanitize_filename(track_id)}_{base_name}"
        sto_filename = f"{base_name}.sto"

        vault_car_dir = get_vault_root() / sanitize_filename(car_path)
        vault_car_dir.mkdir(parents=True, exist_ok=True)
        vault_file_path = vault_car_dir / sto_filename
        vault_file_path.write_bytes(file_bytes)

        # Subir tambien directo a la carpeta de iRacing en !_Setuponks (tanto con su nombre como PARA_ESTA_CARRERA_<pista>.sto)
        car_dir = get_iracing_setups_root() / car_path
        target_game_dir = car_dir / "!_Setuponks"
        target_game_dir.mkdir(parents=True, exist_ok=True)
        target_game_path = target_game_dir / sto_filename
        target_game_path.write_bytes(file_bytes)

        quick_name = f"PARA_ESTA_CARRERA_{sanitize_filename(track_id or track_name)[:22]}.sto"
        quick_game_path = target_game_dir / quick_name
        try:
            quick_game_path.write_bytes(file_bytes)
        except OSError:
            quick_name = sto_filename
            quick_game_path = target_game_path

        entries = self._load_index()
        entries = [e for e in entries if not (e.get("car_path") == car_path and e.get("filename") == sto_filename)]
        entries.insert(0, {
            "car_path": car_path,
            "track_id": track_id,
            "track_name": track_name,
            "track_temp_c": round(track_temp_c, 1),
            "is_wet": track_wetness >= 4,
            "balance_style": balance_style,
            "filename": sto_filename,
            "vault_path": str(vault_file_path),
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        self._save_index(entries)

        self.last_inject_result = {
            "ok": True,
            "filename": quick_name,
            "source_filename": sto_filename,
            "game_relative_path": f"!_Setuponks/{quick_name}",
            "full_path": str(quick_game_path),
            "reason": f"Listo para cargar en 1 clic: Mis reglajes > !_Setuponks > {quick_name}",
        }
        return {
            "ok": True,
            "filename": quick_name,
            "full_path": str(quick_game_path),
            "message": f"Instalado en iRacing: abre Mis reglajes > !_Setuponks > {quick_name}",
        }

    def activate_existing_sto_for_race(
        self,
        car_path: str,
        track_id: str,
        source_filename: str,
    ) -> Dict[str, Any]:
        """Copia un .sto de la Boveda o de la carpeta local del carro como `!_Setuponks/PARA_ESTA_CARRERA_<pista>.sto`."""
        if not car_path or not source_filename:
            return {"ok": False, "message": "Selecciona un archivo .sto valido."}
        car_dir = get_iracing_setups_root() / car_path
        src_candidates: List[Path] = []
        for e in self._load_index():
            if e.get("car_path") == car_path and e.get("filename") == source_filename:
                vp = Path(str(e.get("vault_path", "")))
                if vp.exists():
                    src_candidates.append(vp)
        local_rel = car_dir / source_filename
        if local_rel.exists():
            src_candidates.append(local_rel)
        if not src_candidates and car_dir.exists():
            for p in car_dir.rglob("*.sto"):
                if p.name == os.path.basename(source_filename):
                    src_candidates.append(p)
                    break
        if not src_candidates:
            return {"ok": False, "message": f"No se encontro {source_filename} en disco."}

        src = src_candidates[0]
        target_dir = car_dir / "!_Setuponks"
        target_dir.mkdir(parents=True, exist_ok=True)
        dest_name = f"PARA_ESTA_CARRERA_{sanitize_filename(track_id)[:22]}.sto"
        dest = target_dir / dest_name
        try:
            if src.resolve() != dest.resolve():
                shutil.copy2(src, dest)
            self.last_inject_result = {
                "ok": True,
                "filename": dest_name,
                "source_filename": src.name,
                "game_relative_path": f"!_Setuponks/{dest_name}",
                "full_path": str(dest),
                "reason": f"Activado desde {src.name} para abrir en 1 clic.",
            }
            return {
                "ok": True,
                "filename": dest_name,
                "full_path": str(dest),
                "message": f"Listo en iRacing: abre Mis reglajes > !_Setuponks > {dest_name}",
            }
        except OSError as exc:
            return {"ok": False, "message": f"No se pudo copiar el setup: {exc}"}

    def open_car_setuponks_folder(self, car_path: str) -> Dict[str, Any]:
        """Abre la subcarpeta `Documents/iRacing/setups/<car_path>/!_Setuponks` en el Explorador de Windows."""
        base = get_iracing_setups_root()
        target = (base / car_path / "!_Setuponks") if car_path else base
        try:
            target.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(target))  # type: ignore[attr-defined]
            return {"ok": True, "path": str(target), "message": f"Carpeta abierta: {target}"}
        except OSError as exc:
            return {"ok": False, "path": str(target), "message": f"Ruta: {target} ({exc})"}

    def find_best_vault_entry(
        self,
        car_path: str,
        track_id: str,
        track_temp_c: float,
        track_wetness: int,
        balance_style: str,
        require_same_track: bool = False,
    ) -> Optional[Dict[str, Any]]:
        is_wet = track_wetness >= 4
        candidates = [e for e in self._load_index() if e.get("car_path") == car_path]
        best_entry: Optional[Dict[str, Any]] = None
        best_score = -9999.0

        for e in candidates:
            if require_same_track and e.get("track_id") != track_id:
                continue
            vpath = Path(str(e.get("vault_path", "")))
            if not vpath.exists():
                continue
            score = 0.0
            if e.get("track_id") == track_id:
                score += 100.0
            if bool(e.get("is_wet")) == is_wet:
                score += 60.0
            else:
                score -= 60.0
            temp_diff = abs(float(e.get("track_temp_c", 26.0)) - track_temp_c)
            score -= temp_diff * 1.5
            if e.get("balance_style") == balance_style:
                score += 15.0
            if score > best_score:
                best_score = score
                best_entry = e
        return best_entry

    def force_inject_saved_combo_sto(
        self,
        car_path: str,
        track_id: str,
        track_temp_c: float,
        track_wetness: int,
        balance_style: str,
        preferred_filename: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Inyecta explícitamente en My Setups > !_Setuponks el .sto guardado de este Carro + Circuito."""
        if not car_path:
            return None
        entries = [e for e in self._load_index() if e.get("car_path") == car_path]
        chosen: Optional[Dict[str, Any]] = None
        if preferred_filename:
            for e in entries:
                if e.get("filename") == preferred_filename and Path(str(e.get("vault_path", ""))).exists():
                    chosen = e
                    break
        if chosen is None:
            chosen = self.find_best_vault_entry(
                car_path, track_id, track_temp_c, track_wetness, balance_style, require_same_track=True
            )
        if chosen is None:
            return None

        src = Path(str(chosen["vault_path"]))
        car_dir = get_iracing_setups_root() / car_path
        target_dir = car_dir / "!_Setuponks"
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            mode_lbl = "ESPORTS" if balance_style in ("esports", "agile") else ("SEGURO" if balance_style == "safe" else "BAL")
            dest_name = f"PARA_ESTA_CARRERA_{sanitize_filename(track_id)}_{mode_lbl}.sto"
            dest = target_dir / dest_name
            shutil.copy2(src, dest)
            self.last_inject_result = {
                "ok": True,
                "filename": dest_name,
                "source_filename": chosen.get("filename"),
                "game_relative_path": f"!_Setuponks/{dest_name}",
                "full_path": str(dest),
                "reason": f"Setup anterior restaurado en My Setups ({chosen.get('filename')}).",
            }
            return self.last_inject_result
        except OSError:
            return None

    def maybe_auto_inject_for_session(
        self,
        car_path: str,
        track_id: str,
        track_temp_c: float,
        track_wetness: int,
        balance_style: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Cuando el usuario entra a una sesión, busca el .sto más cercano por pista, lluvia y temperatura
        y lo copia automáticamente a `Documents/iRacing/setups/<car_path>/!_Setuponks/` para esa carrera.
        """
        if not self.auto_inject_enabled or not car_path:
            return self.last_inject_result

        is_wet = track_wetness >= 4
        temp_bucket = int(round(track_temp_c / 3.0) * 3)
        sig = f"{car_path}::{track_id}::{is_wet}::{temp_bucket}::{balance_style}"
        if sig == self._last_injected_signature and self.last_inject_result:
            return self.last_inject_result

        candidates = [e for e in self._load_index() if e.get("car_path") == car_path]
        best_entry: Optional[Dict[str, Any]] = None
        best_score = -9999.0

        for e in candidates:
            vpath = Path(str(e.get("vault_path", "")))
            if not vpath.exists():
                continue
            score = 0.0
            if e.get("track_id") == track_id:
                score += 100.0
            if bool(e.get("is_wet")) == is_wet:
                score += 60.0
            else:
                score -= 60.0
            temp_diff = abs(float(e.get("track_temp_c", 26.0)) - track_temp_c)
            score -= temp_diff * 1.5
            if e.get("balance_style") == balance_style:
                score += 15.0
            if score > best_score:
                best_score = score
                best_entry = e

        # Si no hay nada en la bóveda aún, buscar si el usuario ya tiene algún .sto para esa pista en su carpeta del carro
        car_dir = get_iracing_setups_root() / car_path
        if best_entry is None and car_dir.exists():
            track_kw = sanitize_filename(track_id).lower()
            for p in car_dir.rglob("*.sto"):
                if "!_setuponks" in str(p).lower():
                    continue
                if track_kw and track_kw in p.stem.lower():
                    target_dir = car_dir / "!_Setuponks"
                    target_dir.mkdir(parents=True, exist_ok=True)
                    dest_name = f"PARA_ESTA_CARRERA_{sanitize_filename(track_id)}.sto"
                    dest = target_dir / dest_name
                    try:
                        shutil.copy2(p, dest)
                        self._last_injected_signature = sig
                        self.last_inject_result = {
                            "ok": True,
                            "filename": dest_name,
                            "source_filename": p.name,
                            "game_relative_path": f"!_Setuponks/{dest_name}",
                            "full_path": str(dest),
                            "reason": f"Copiado automáticamente desde tu carpeta local ({p.name}) para esta pista.",
                        }
                        return self.last_inject_result
                    except OSError:
                        pass

        if best_entry is not None:
            src = Path(str(best_entry["vault_path"]))
            target_dir = car_dir / "!_Setuponks"
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
                mode_lbl = "ESPORTS" if balance_style in ("esports", "agile") else ("SEGURO" if balance_style == "safe" else "BAL")
                dest_name = f"PARA_ESTA_CARRERA_{sanitize_filename(track_id)}_{mode_lbl}.sto"
                dest = target_dir / dest_name
                shutil.copy2(src, dest)
                self._last_injected_signature = sig
                self.last_inject_result = {
                    "ok": True,
                    "filename": dest_name,
                    "source_filename": best_entry.get("filename"),
                    "game_relative_path": f"!_Setuponks/{dest_name}",
                    "full_path": str(dest),
                    "reason": (
                        f"Auto-inyectado desde Bóveda ({best_entry.get('filename')}, "
                        f"guardado a {best_entry.get('track_temp_c')} °C)."
                    ),
                }
                return self.last_inject_result
            except OSError:
                pass

        self._last_injected_signature = sig
        self.last_inject_result = None
        return None
