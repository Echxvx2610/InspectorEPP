"""
Ventana Principal — Guardián EPP (PyQt-Fluent-Widgets).
FluentWindow con NavigationInterface reemplaza al sidebar QSS + QStackedWidget.

Incluye captura global de excepciones: si algo revienta en el arranque,
se escribe el traceback a guardian_error.log (y se muestra un diálogo con rate-limit)
en lugar de que la consola se cierre sin mostrar nada.
"""

import sys
import os
import json
import time
from pathlib import Path
import traceback

# Asegurar que la raíz del proyecto esté en sys.path para ejecuciones directas
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from qfluentwidgets import (
    FluentWindow, NavigationItemPosition, FluentIcon as FIF,
    setTheme, Theme, Dialog, qconfig
)

from src import paths

_last_error_dialog_time = 0.0

THEME_MAP = {
    "DARK": Theme.DARK,
    "LIGHT": Theme.LIGHT,
    "AUTO": Theme.AUTO,
}


def load_theme_mode() -> str:
    """Lee la preferencia de tema desde config/settings.json ('AUTO' por defecto)."""
    if os.path.exists(paths.SETTINGS_PATH):
        try:
            with open(paths.SETTINGS_PATH, "r", encoding="utf-8") as f:
                mode = str(json.load(f).get("theme_mode", "AUTO")).strip().upper()
                if mode in THEME_MAP:
                    return mode
        except Exception:
            pass
    return "AUTO"


def apply_theme_mode(mode: str):
    """Aplica Theme.AUTO, Theme.DARK o Theme.LIGHT de qfluentwidgets."""
    norm = str(mode or "AUTO").strip().upper()
    setTheme(THEME_MAP.get(norm, Theme.AUTO))


def _excepthook(exc_type, exc_value, exc_tb):
    """Escribe cualquier excepción no capturada a guardian_error.log con rate-limit para evitar congelamiento."""
    global _last_error_dialog_time
    msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(msg, file=sys.stderr, flush=True)  # a consola por si se ejecuta desde terminal
    try:
        log_path = PROJECT_ROOT / "guardian_error.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(msg + "\n" + "-" * 60 + "\n")
    except Exception:
        pass

    # Rate-limit estricto: máximo 1 diálogo cada 15 segundos para no saturar bucles de eventos Qt
    now = time.time()
    if now - _last_error_dialog_time > 15.0:
        _last_error_dialog_time = now
        try:
            dlg = Dialog("Error inesperado", msg[-800:], None)
            dlg.cancelButton.hide()
            dlg.buttonLayout.insertStretch(0)
            dlg.exec()
        except Exception:
            pass


sys.excepthook = _excepthook


class MainWindow(FluentWindow):
    def __init__(self):
        # Aplicar el tema antes de construir FluentWindow para que la sidebar
        # y el fondo arranquen directamente con el tema correcto.
        apply_theme_mode(load_theme_mode())

        super().__init__()
        self.setWindowTitle("Guardián EPP — Seguridad Industrial")
        self.resize(1280, 780)
        self.setMinimumSize(1080, 680)

        self._last_frame = None

        # ── Vistas (cada una es ScrollArea con objectName único) ──
        from src.ui.monitor import MonitorView
        from src.ui.zone_editor import ZoneEditorView
        from src.ui.rules_editor import RulesEditorView
        from src.ui.events_view import EventsView
        from src.ui.settings_view import SettingsView

        self.view_monitor = MonitorView(self)
        self.view_zones = ZoneEditorView(self)
        self.view_rules = RulesEditorView(self)
        self.view_events = EventsView(self)
        self.view_settings = SettingsView(self)

        # Los widgets Fluent se actualizan solos con setTheme(); estas vistas
        # tienen fondos/colores propios (video, lienzo, tarjetas) que hay que
        # reaplicar al cambiar entre tema claro y oscuro.
        qconfig.themeChangedFinished.connect(self._refresh_custom_theme)

        # ── Navegación (reemplaza el sidebar manual) ──
        # NOTA: FluentWindow registra cada interfaz automáticamente;
        # NO llamar a initNavigation() (no existe en FluentWindow).
        self.addSubInterface(self.view_monitor, FIF.VIDEO, "Monitoreo")
        self.addSubInterface(self.view_zones, FIF.PIN, "Zonas")
        self.addSubInterface(self.view_rules, FIF.DOCUMENT, "Reglas")
        self.addSubInterface(self.view_events, FIF.HISTORY, "Historial")
        self.addSubInterface(self.view_settings, FIF.SETTING, "Ajustes")

        # Ítem informativo fijo abajo (equivale al "v1.0 MVP")
        self.navigationInterface.addItem(
            routeKey="version",
            icon=FIF.INFO,
            text="v1.0 MVP",
            selectable=False,
            onClick=lambda: None,
            position=NavigationItemPosition.BOTTOM,
            tooltip="Guardián EPP v1.0",
        )

        # ── Señales entre vistas ──
        self.view_monitor.camera_changed.connect(self._on_camera_changed)
        self.view_zones.zones_updated.connect(self._on_zones_updated)
        self.view_zones.camera_selected.connect(self._on_zones_camera_selected)
        self.view_rules.rules_updated.connect(self._on_rules_updated)
        self.view_settings.settings_changed.connect(self._on_settings_changed)

        # ── Worker de video ──
        from src.ui.video_worker import VideoWorker
        self.video_worker = VideoWorker(source=0, parent=self)
        self.video_worker.frame_ready.connect(self._on_frame_received)
        self.video_worker.start()

    def _on_frame_received(self, frame, meta):
        try:
            if frame is not None:
                self._last_frame = frame
                self.view_monitor.update_frame(frame, meta)
                # Alimentar el lienzo del editor de zonas con el frame SIN
                # anotaciones (para trazarse encima); la vista se auto-limita
                # a ~5 Hz y solo repinta cuando su pestaña está activa.
                if self.view_zones.isVisible():
                    self.view_zones.set_sample_frame(meta.get("raw", frame))
            else:
                self.view_monitor.update_frame(frame, meta)

            events = meta.get("events", [])
            for ev in events:
                try:
                    self.view_events.add_event(
                        ev["ts"], ev["cam"], ev["zone"], ev["person"],
                        ev["infraction"], ev["rule"], ev["relay"]
                    )
                except Exception as ex:
                    print(f"Error registrando evento en auditoría: {ex}", file=sys.stderr)
        except Exception as ex:
            print(f"Error procesando frame en MainWindow: {ex}", file=sys.stderr)

    def _on_camera_changed(self, source, _is_sim=False):
        self.video_worker.set_source(source)

    def _on_zones_camera_selected(self, cam_key):
        """El editor de zonas pidió otra cámara: apuntar el worker a esa
        fuente y sincronizar el combo de Monitoreo en silencio."""
        try:
            source = int(str(cam_key).split("_")[-1])
        except ValueError:
            return
        self.video_worker.set_source(source)
        self.view_monitor.set_source_index(source)

    def _on_settings_changed(self, settings):
        apply_theme_mode(settings.get("theme_mode", "AUTO"))
        if hasattr(self, "video_worker"):
            self.video_worker.apply_settings(settings)

    def _refresh_custom_theme(self):
        """Recolorea las partes de la UI que no usan estilos Fluent."""
        for view in (self.view_monitor, self.view_zones, self.view_events):
            refresh = getattr(view, "refresh_theme", None)
            if callable(refresh):
                refresh()

    def _on_zones_updated(self):
        if hasattr(self, "video_worker"):
            self.video_worker.reload_zones()
        self.view_events.refresh_zones()
        if self._last_frame is not None:
            self.view_zones.set_sample_frame(self._last_frame)

    def _on_rules_updated(self):
        if hasattr(self, "video_worker"):
            self.video_worker.reload_rules()
            # Al renombrar/eliminar un perfil se puede actualizar
            # zones.json (perfil de las zonas): refrescar el worker también.
            self.video_worker.reload_zones()
        self.view_zones._load_profiles()

    def closeEvent(self, event):
        if hasattr(self, "video_worker"):
            if self.video_worker.isRunning():
                self.video_worker.stop()
            self.video_worker.arduino.close()
            self.video_worker.alert_system.close()
            self.video_worker.detector.close()
        event.accept()


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
