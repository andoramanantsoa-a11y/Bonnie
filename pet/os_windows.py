"""Étape 3 : Détection des fenêtres Windows (guide §3.2).

Transforme les fenêtres ouvertes en « plateformes » : le bord supérieur de
chaque fenêtre, découpé en morceaux réellement visibles, sur lesquels Bonnie
peut se poser.

- Appels Win32 via ctypes (pas besoin de pywin32)
- Bords visibles via DWM (GetWindowRect inclut des bordures invisibles de ~7 px)
- Ignore : fenêtres réduites, « cloaked » (fantômes UWP / autres bureaux
  virtuels), fenêtres outils, fenêtres de ce programme, bureau, barre des tâches,
  fenêtres maximisées ou collées en haut de l'écran
- Ordre Z : EnumWindows énumère du premier plan vers l'arrière-plan ; un bord
  caché par une fenêtre placée au-dessus est retiré
- Mise à l'échelle Windows (125 %, 150 %…) : Win32 renvoie des pixels
  physiques, Qt travaille en pixels logiques -> conversion par écran

La logique de découpage (build_platforms) est indépendante de Windows pour
pouvoir être testée partout.
"""
import os
import sys
from dataclasses import dataclass

from PyQt6.QtGui import QGuiApplication

IS_WINDOWS = sys.platform == "win32"


# --- Modèle -------------------------------------------------------------------
@dataclass(frozen=True)
class RawWindow:
    """Fenêtre visible, coordonnées logiques Qt."""
    hwnd: int
    left: float
    top: float
    right: float
    bottom: float
    can_stand: bool      # son bord supérieur peut servir de plateforme
    occludes: bool       # elle masque ce qui est derrière elle


@dataclass(frozen=True)
class Platform:
    hwnd: int
    y: float                                   # hauteur du bord supérieur
    left: float                                # bord gauche de la fenêtre (pour suivre ses déplacements)
    segments: tuple[tuple[float, float], ...]  # morceaux visibles (x1, x2)

    def supports(self, x: float) -> bool:
        return any(a <= x <= b for a, b in self.segments)

    def shifted(self, dx: float, dy: float) -> "Platform":
        return Platform(self.hwnd, self.y + dy, self.left + dx,
                        tuple((a + dx, b + dx) for a, b in self.segments))


# --- Logique pure ---------------------------------------------------------------
def _subtract(segments: list[tuple[float, float]], a: float, b: float) -> list[tuple[float, float]]:
    out = []
    for x1, x2 in segments:
        if b <= x1 or a >= x2:
            out.append((x1, x2))
            continue
        if a > x1:
            out.append((x1, a))
        if b < x2:
            out.append((b, x2))
    return out


def build_platforms(windows: list[RawWindow], min_width: float) -> list[Platform]:
    """windows doit être dans l'ordre Z (premier plan d'abord)."""
    platforms = []
    above: list[RawWindow] = []
    for w in windows:
        if w.can_stand:
            y = w.top
            segments = [(w.left, w.right)]
            for o in above:
                if o.top <= y < o.bottom:  # cette fenêtre couvre la ligne du bord
                    segments = _subtract(segments, o.left, o.right)
                    if not segments:
                        break
            segments = [(a, b) for a, b in segments if b - a >= min_width]
            if segments:
                platforms.append(Platform(w.hwnd, y, w.left, tuple(segments)))
        if w.occludes:
            above.append(w)
    return platforms


# --- Conversion pixels physiques -> logiques ------------------------------------
def _to_logical(left: int, top: int, right: int, bottom: int):
    """Retourne (left, top, right, bottom, écran) en coordonnées logiques Qt.

    Qt garde l'origine de chaque écran en pixels natifs et met à l'échelle
    autour de cette origine.
    """
    cx, cy = (left + right) / 2, (top + bottom) / 2
    screens = QGuiApplication.screens()
    screen = QGuiApplication.primaryScreen()
    for s in screens:
        g, dpr = s.geometry(), s.devicePixelRatio()
        if g.x() <= cx < g.x() + g.width() * dpr and g.y() <= cy < g.y() + g.height() * dpr:
            screen = s
            break
    g, dpr = screen.geometry(), screen.devicePixelRatio()
    ox, oy = g.x(), g.y()
    return (ox + (left - ox) / dpr, oy + (top - oy) / dpr,
            ox + (right - ox) / dpr, oy + (bottom - oy) / dpr, screen)


# --- Win32 ------------------------------------------------------------------------
if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _dwmapi = ctypes.WinDLL("dwmapi")

    _EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.EnumWindows.argtypes = [_EnumWindowsProc, wintypes.LPARAM]
    _user32.EnumWindows.restype = wintypes.BOOL
    for _name in ("IsWindow", "IsWindowVisible", "IsIconic", "IsZoomed"):
        getattr(_user32, _name).argtypes = [wintypes.HWND]
        getattr(_user32, _name).restype = wintypes.BOOL
    _user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetWindowLongW.restype = ctypes.c_long
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    _user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.GetClassNameW.restype = ctypes.c_int
    _user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    _user32.GetWindowTextLengthW.restype = ctypes.c_int
    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL
    _dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    _dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

    class _LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    _kernel32 = ctypes.WinDLL("kernel32")
    _kernel32.GetTickCount.restype = wintypes.DWORD
    _user32.GetLastInputInfo.argtypes = [ctypes.POINTER(_LASTINPUTINFO)]
    _user32.GetLastInputInfo.restype = wintypes.BOOL

    _DWMWA_EXTENDED_FRAME_BOUNDS = 9
    _DWMWA_CLOAKED = 14
    _GWL_EXSTYLE = -20
    _WS_EX_TRANSPARENT = 0x00000020
    _WS_EX_TOOLWINDOW = 0x00000080
    _WS_EX_NOACTIVATE = 0x08000000
    _IGNORED_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
    _OWN_PID = os.getpid()

    def _is_cloaked(hwnd) -> bool:
        value = ctypes.c_int(0)
        hr = _dwmapi.DwmGetWindowAttribute(hwnd, _DWMWA_CLOAKED, ctypes.byref(value), ctypes.sizeof(value))
        return hr == 0 and value.value != 0

    def _physical_rect(hwnd) -> tuple[int, int, int, int]:
        r = wintypes.RECT()
        hr = _dwmapi.DwmGetWindowAttribute(hwnd, _DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r))
        if hr != 0:
            _user32.GetWindowRect(hwnd, ctypes.byref(r))
        return r.left, r.top, r.right, r.bottom

    def _pid(hwnd) -> int:
        pid = wintypes.DWORD(0)
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def _class_name(hwnd) -> str:
        buf = ctypes.create_unicode_buffer(256)
        _user32.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def _shown(hwnd) -> bool:
        return bool(_user32.IsWindowVisible(hwnd)) and not _user32.IsIconic(hwnd) and not _is_cloaked(hwnd)

    def _enum_windows(min_headroom: float) -> list[RawWindow]:
        result: list[RawWindow] = []

        def callback(hwnd, _lparam):
            try:
                if not _shown(hwnd) or _pid(hwnd) == _OWN_PID:
                    return True
                if _class_name(hwnd) in _IGNORED_CLASSES:
                    return True
                ex = _user32.GetWindowLongW(hwnd, _GWL_EXSTYLE)
                left, top, right, bottom, screen = _to_logical(*_physical_rect(hwnd))
                if right - left < 20 or bottom - top < 20:
                    return True

                click_through = bool(ex & _WS_EX_TRANSPARENT)  # overlays (jeux, enregistreurs…)
                overlay_like = bool(ex & (_WS_EX_TOOLWINDOW | _WS_EX_NOACTIVATE))
                area = screen.availableGeometry()
                can_stand = (
                    not click_through and not overlay_like
                    and _user32.GetWindowTextLengthW(hwnd) > 0
                    and not _user32.IsZoomed(hwnd)
                    and right - left >= 100 and bottom - top >= 50
                    and top - area.top() >= min_headroom      # place pour Bonnie au-dessus
                    and top < area.bottom()
                )
                result.append(RawWindow(int(hwnd), left, top, right, bottom,
                                        can_stand=can_stand, occludes=not click_through))
            except Exception:
                pass  # une fenêtre qui disparaît pendant le scan : on l'ignore
            return True

        _user32.EnumWindows(_EnumWindowsProc(callback), 0)
        return result


# --- API publique -------------------------------------------------------------------
def scan_platforms(min_width: float, min_headroom: float) -> list[Platform]:
    """Plateformes actuellement visibles (liste vide hors Windows)."""
    if not IS_WINDOWS:
        return []
    return build_platforms(_enum_windows(min_headroom), min_width)


def system_idle_seconds() -> float | None:
    """Secondes depuis la dernière action clavier/souris sur tout le PC
    (None hors Windows)."""
    if not IS_WINDOWS:
        return None
    info = _LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if not _user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    # GetTickCount repasse à 0 tous les ~49 jours : masque 32 bits
    return ((_kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


def window_top_left(hwnd: int) -> tuple[float, float] | None:
    """Position actuelle (logique) du coin haut-gauche d'une fenêtre, ou None
    si elle est fermée, cachée, réduite ou cloaked. Appel rapide : utilisé à
    chaque image pour suivre la fenêtre sur laquelle Bonnie est posée."""
    if not IS_WINDOWS:
        return None
    if not _user32.IsWindow(hwnd) or not _shown(hwnd) or _user32.IsZoomed(hwnd):
        return None
    left, top, _right, _bottom, _screen = _to_logical(*_physical_rect(hwnd))
    return left, top