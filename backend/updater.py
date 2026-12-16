"""
Verificador y descargador de actualizaciones desde GitHub Releases (Santa565/Setuponks).
Consulta la API pública de GitHub para detectar nuevas versiones y permite descargar
con un clic el instalador más reciente en la carpeta de Descargas del usuario.
"""

from __future__ import annotations
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
import httpx

GITHUB_OWNER = "Santa565"
GITHUB_REPO = "Setuponks"
RELEASES_API_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"


def parse_semver(version_str: str) -> Tuple[int, int, int]:
    cleaned = (version_str or "").strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", cleaned)[:3]]
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def is_newer_version(latest_tag: str, current_version: str) -> bool:
    return parse_semver(latest_tag) > parse_semver(current_version)


class ReleaseUpdater:
    def __init__(self, current_version: str) -> None:
        self.current_version = current_version
        self._last_check_ts: float = 0.0
        self._cached_info: Dict[str, Any] = {
            "current_version": current_version,
            "latest_version": current_version,
            "update_available": False,
            "release_url": RELEASES_PAGE_URL,
            "installer_download_url": "",
            "installer_filename": "",
            "release_notes": "",
            "checked": False,
            "error": "",
        }

    def check_for_updates(self, force: bool = False) -> Dict[str, Any]:
        now = time.time()
        # Cachear 15 minutos salvo que el usuario pulse "Buscar actualizaciones" manualmente
        if not force and self._cached_info.get("checked") and (now - self._last_check_ts) < 900:
            return self._cached_info

        try:
            with httpx.Client(timeout=6.0, follow_redirects=True) as client:
                resp = client.get(
                    RELEASES_API_URL,
                    headers={"Accept": "application/vnd.github+json", "User-Agent": f"Setuponks/{self.current_version}"},
                )
            if resp.status_code != 200:
                self._cached_info = {
                    **self._cached_info,
                    "checked": True,
                    "error": f"No se pudo consultar GitHub (HTTP {resp.status_code})",
                }
                self._last_check_ts = now
                return self._cached_info

            data = resp.json()
            tag = str(data.get("tag_name") or "").strip()
            html_url = str(data.get("html_url") or RELEASES_PAGE_URL)
            notes = str(data.get("body") or "")

            installer_url = ""
            installer_name = ""
            portable_url = ""
            portable_name = ""
            for asset in data.get("assets") or []:
                aname = str(asset.get("name") or "")
                aurl = str(asset.get("browser_download_url") or "")
                low = aname.lower()
                if low.endswith(".exe") and "instalador" in low:
                    installer_url = aurl
                    installer_name = aname
                elif low.endswith(".exe") and not portable_url:
                    portable_url = aurl
                    portable_name = aname

            chosen_url = installer_url or portable_url
            chosen_name = installer_name or portable_name

            self._cached_info = {
                "current_version": self.current_version,
                "latest_version": tag.lstrip("vV") or self.current_version,
                "latest_tag": tag or f"v{self.current_version}",
                "update_available": is_newer_version(tag, self.current_version),
                "release_url": html_url,
                "installer_download_url": chosen_url,
                "installer_filename": chosen_name,
                "release_notes": notes[:1200],
                "checked": True,
                "error": "",
            }
            self._last_check_ts = now
        except Exception as exc:
            self._cached_info = {
                **self._cached_info,
                "checked": True,
                "error": f"Sin conexión para verificar actualizaciones: {exc}",
            }
            self._last_check_ts = now

        return self._cached_info

    def download_and_launch_update(self, launch_installer: bool = True) -> Dict[str, Any]:
        info = self.check_for_updates(force=True)
        url = info.get("installer_download_url") or ""
        filename = info.get("installer_filename") or f"Setuponks-Instalador-{info.get('latest_tag', 'nuevo')}.exe"
        if not url:
            return {
                "ok": False,
                "message": "No se encontró el ejecutable en el Release. Abre GitHub manualmente.",
                "release_url": info.get("release_url", RELEASES_PAGE_URL),
            }

        downloads_dir = Path(os.path.expanduser("~")) / "Downloads"
        downloads_dir.mkdir(parents=True, exist_ok=True)
        dest_path = downloads_dir / filename

        try:
            with httpx.Client(timeout=120.0, follow_redirects=True) as client:
                with client.stream("GET", url, headers={"User-Agent": f"Setuponks/{self.current_version}"}) as r:
                    r.raise_for_status()
                    with open(dest_path, "wb") as f:
                        for chunk in r.iter_bytes(chunk_size=65536):
                            if chunk:
                                f.write(chunk)
        except Exception as exc:
            return {
                "ok": False,
                "message": f"Error descargando actualización: {exc}",
                "release_url": info.get("release_url", RELEASES_PAGE_URL),
            }

        if launch_installer and os.name == "nt":
            try:
                subprocess.Popen([str(dest_path)], close_fds=True)
            except Exception as exc:
                return {
                    "ok": True,
                    "downloaded_path": str(dest_path),
                    "launched": False,
                    "message": f"Descargado en {dest_path}. Ábrelo manualmente ({exc}).",
                }

        return {
            "ok": True,
            "downloaded_path": str(dest_path),
            "launched": bool(launch_installer),
            "message": f"Actualización descargada e iniciada desde {dest_path}.",
        }
