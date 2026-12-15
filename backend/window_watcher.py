"""
Detector en tiempo real de foco de ventana en Windows (Win32 API + psutil).
Permite que Setuponks sepa cuándo el jugador está dentro de iRacing (`iRacingSim64DX11.exe`)
para activar el modo Compacto Always-on-Top, y cuándo hace `Alt + Tab` fuera del juego
para desplegar el Dashboard Completo.
"""

from __future__ import annotations
import ctypes
from typing import Dict, Optional
import psutil

IRACING_PROCESS_NAMES = {
    "iracingsim64dx11.exe",
    "iracingsim64.exe",
}


class WindowFocusWatcher:
    def __init__(self) -> None:
        self._user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None
        # Modo de visualización: "auto" (cambia con Alt+Tab / foco en iRacing), "dashboard" o "overlay"
        self.window_mode_preference: str = "auto"
        # Permite probar el cambio automático al entrar al juego incluso sin abrir iRacing
        self.simulated_iracing_focus: bool = False

    def get_foreground_process_name(self) -> str:
        if self._user32 is None:
            return ""
        try:
            hwnd = self._user32.GetForegroundWindow()
            if not hwnd:
                return ""
            pid = ctypes.c_ulong(0)
            self._user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return ""
            proc = psutil.Process(pid.value)
            return (proc.name() or "").lower()
        except Exception:
            return ""

    def is_iracing_running(self) -> bool:
        try:
            for p in psutil.process_iter(["name"]):
                name = (p.info.get("name") or "").lower()
                if name in IRACING_PROCESS_NAMES:
                    return True
        except Exception:
            pass
        return False

    def get_window_state(self) -> Dict[str, object]:
        fg_proc = self.get_foreground_process_name()
        real_iracing_focused = fg_proc in IRACING_PROCESS_NAMES
        iracing_focused = real_iracing_focused or self.simulated_iracing_focus

        if self.window_mode_preference == "overlay":
            target_view = "overlay"
        elif self.window_mode_preference == "dashboard":
            target_view = "dashboard"
        else:
            # Modo "auto": si iRacing tiene foco -> Always-on-Top Overlay; al hacer Alt+Tab -> Dashboard completo
            target_view = "overlay" if iracing_focused else "dashboard"

        return {
            "preference": self.window_mode_preference,
            "foreground_process": fg_proc,
            "real_iracing_focused": real_iracing_focused,
            "simulated_iracing_focus": self.simulated_iracing_focus,
            "iracing_focused": iracing_focused,
            "target_view": target_view,  # "dashboard" | "overlay"
        }
