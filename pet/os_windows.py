"""Étape 3 : Détection des fenêtres Windows (guide §3.2).

Points à gérer :
- exclure la fenêtre du pet lui-même (comparer hwnd avec int(widget.winId()))
- exclure les fenêtres "cloaked" (UWP fantômes) via DwmGetWindowAttribute(DWMWA_CLOAKED)
- convertir pixels physiques Win32 -> pixels logiques Qt (devicePixelRatio)
- ignorer les fenêtres masquées par d'autres (ordre Z d'EnumWindows)
"""
import sys

if sys.platform == "win32":
    import win32gui
else:  # permet de lancer le reste de l'app hors Windows
    win32gui = None


def get_visible_windows(exclude_hwnd: int | None = None) -> list[tuple[int, int, int, int]]:
    """Retourne les rectangles (left, top, right, bottom) des fenêtres visibles."""
    if win32gui is None:
        return []

    windows: list[tuple[int, int, int, int]] = []

    def callback(hwnd, _extra):
        if hwnd == exclude_hwnd:
            return True
        if win32gui.IsWindowVisible(hwnd) and not win32gui.IsIconic(hwnd):
            rect = win32gui.GetWindowRect(hwnd)
            if rect[2] - rect[0] > 100 and rect[3] - rect[1] > 100:
                windows.append(rect)
        return True

    win32gui.EnumWindows(callback, None)
    return windows
