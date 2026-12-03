"""
Ajustes del Sistema — PyQt-Fluent-Widgets.
Reestructurado con el patrón nativo de qfluentwidgets: SettingCardGroup + SettingCards.
"""

import os
import json
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QSpacerItem, QSizePolicy

from qfluentwidgets import (
    ScrollArea, SettingCardGroup, SettingCard, PushSettingCard,
    SwitchButton, Slider, SpinBox, LineEdit, ComboBox, BodyLabel,
    FluentIcon as FIF, InfoBar, InfoBarPosition, SubtitleLabel
)

from src import paths
from src.arduino_controller import default_serial_port

SETTINGS_PATH = str(paths.SETTINGS_PATH)


class _InputMixin:
    """Añade un widget de entrada al lado derecho de una SettingCard."""

    def _add_widget(self, widget, width=220):
        widget.setFixedWidth(width)
        self.hBoxLayout.addWidget(widget, 0, Qt.AlignRight)
        self.hBoxLayout.addSpacing(16)


class ThemeCard(SettingCard, _InputMixin):
    """Selector de tema de la interfaz (Automático / Oscuro / Claro)."""

    def __init__(self, config, parent=None):
        super().__init__(
            FIF.PALETTE,
            "Tema de la interfaz",
            "Automático sigue el tema del sistema operativo",
            parent=parent,
        )
        self.combo = ComboBox(self)
        self.combo.addItem("Automático (sistema)", userData="AUTO")
        self.combo.addItem("Oscuro", userData="DARK")
        self.combo.addItem("Claro", userData="LIGHT")
        current = str(config.get("theme_mode", "AUTO")).strip().upper()
        idx = self.combo.findData(current)
        if idx >= 0:
            self.combo.setCurrentIndex(idx)
        self._add_widget(self.combo)

    def value(self):
        return self.combo.currentData() or "AUTO"


class ConfidenceCard(SettingCard, _InputMixin):
    """Umbral de confianza con Slider Fluent."""

    def __init__(self, config, parent=None):
        super().__init__(FIF.SPEED_HIGH, "Umbral de confianza",
                         "Confianza mínima del detector YOLO de personas", parent=parent)
        self.config = config

        self.slider = Slider(Qt.Horizontal, self)
        self.slider.setRange(20, 95)
        self.slider.setValue(int(config.get("confidence_threshold", 0.50) * 100))
        self.slider.setMinimumWidth(160)

        self.value_lbl = BodyLabel(f"{self.slider.value() / 100:.2f}", self)
        self.value_lbl.setMinimumWidth(38)

        row = QWidget(self)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(self.slider)
        lay.addWidget(self.value_lbl)
        self._add_widget(row)

        self.slider.valueChanged.connect(
            lambda v: self.value_lbl.setText(f"{v / 100:.2f}")
        )

    def value(self):
        return self.slider.value() / 100.0


class PpeConfidenceCard(SettingCard, _InputMixin):
    """Umbral de confianza para las clases EPP, con Slider Fluent."""

    def __init__(self, config, parent=None):
        super().__init__(FIF.CERTIFICATE, "Umbral EPP",
                         "Confianza mínima del detector de EPP (0.20 recomendado)", parent=parent)
        self.config = config

        self.slider = Slider(Qt.Horizontal, self)
        self.slider.setRange(15, 90)
        self.slider.setValue(int(config.get("ppe_confidence_threshold", 0.20) * 100))
        self.slider.setMinimumWidth(160)

        self.value_lbl = BodyLabel(f"{self.slider.value() / 100:.2f}", self)
        self.value_lbl.setMinimumWidth(38)

        row = QWidget(self)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(self.slider)
        lay.addWidget(self.value_lbl)
        self._add_widget(row)

        self.slider.valueChanged.connect(
            lambda v: self.value_lbl.setText(f"{v / 100:.2f}")
        )

    def value(self):
        return self.slider.value() / 100.0


class ToggleCard(SettingCard, _InputMixin):
    """Interruptor booleano sin ConfigItem (evita advertencias de qconfig)."""

    def __init__(self, icon, title, content, checked=False, parent=None):
        super().__init__(icon, title, content, parent=parent)
        self.switch = SwitchButton(self)
        self.switch.setChecked(bool(checked))
        self.hBoxLayout.addWidget(self.switch, 0, Qt.AlignRight)
        self.hBoxLayout.addSpacing(16)

    def isChecked(self):
        return self.switch.isChecked()

    def setChecked(self, checked):
        self.switch.setChecked(bool(checked))


class CameraCard(SettingCard, _InputMixin):
    """Fuente de video (índice, RTSP o ruta de archivo)."""

    def __init__(self, config, parent=None):
        super().__init__(FIF.VIDEO, "Fuente de video",
                         "Índice (0, 1...) o URL RTSP", parent=parent)
        self.config = config
        self.edit = LineEdit(self)
        self.edit.setPlaceholderText("0  o  rtsp://...")
        self._add_widget(self.edit)
        self.edit.setText(str(config.get("default_camera", "0")))

    def value(self):
        return self.edit.text().strip() or "0"


class PortCard(SettingCard, _InputMixin):
    """Puerto serial del Arduino Nano."""

    def __init__(self, config, parent=None):
        super().__init__(FIF.SYNC, "Puerto serial",
                         "/dev/ttyUSB0 en Linux, COM3 en Windows", parent=parent)
        self.config = config
        default_port = default_serial_port()
        self.edit = LineEdit(self)
        self.edit.setPlaceholderText("/dev/ttyUSB0  o  COM3")
        self._add_widget(self.edit)
        self.edit.setText(config.get("arduino_port", default_port))

    def value(self):
        return self.edit.text().strip() or default_serial_port()


class GraceSpinCard(SettingCard, _InputMixin):
    """Frames para confirmar violación (anti-parpadeo)."""

    def __init__(self, config, parent=None):
        super().__init__(FIF.STOP_WATCH, "Frames para confirmar violación",
                         "Filtro temporal: frames consecutivos antes de alarmar", parent=parent)
        self.config = config
        self.spin = SpinBox(self)
        self.spin.setRange(1, 60)
        self.spin.setValue(config.get("grace_period_frames", 10))
        self.spin.setSuffix(" frames")
        self._add_widget(self.spin)

    def value(self):
        return self.spin.value()


class CooldownSpinCard(SettingCard, _InputMixin):
    """Cooldown de síntesis de voz."""

    def __init__(self, config, parent=None):
        super().__init__(FIF.VOLUME, "Cooldown voz",
                         "Segundos entre advertencias habladas", parent=parent)
        self.config = config
        self.spin = SpinBox(self)
        self.spin.setRange(1, 30)
        self.spin.setValue(config.get("tts_cooldown_seconds", 4))
        self.spin.setSuffix(" s")
        self._add_widget(self.spin)

    def value(self):
        return self.spin.value()


class SettingsView(ScrollArea):
    settings_changed = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("settingsView")
        self.setWidgetResizable(True)

        self.current_settings = self._defaults()
        self._load_settings()

        self.container = QWidget()
        self.vBox = QVBoxLayout(self.container)
        self.vBox.setContentsMargins(32, 16, 32, 16)
        self.vBox.setSpacing(16)
        self.setWidget(self.container)
        self.enableTransparentBackground()

        # Título de la vista
        self.title = SubtitleLabel("Ajustes del sistema")
        self.vBox.addWidget(self.title)

        # ── Grupo: Apariencia ──
        self.grp_appearance = SettingCardGroup("Apariencia", self.container)
        self.card_theme = ThemeCard(self.current_settings, self.grp_appearance)
        self.grp_appearance.addSettingCard(self.card_theme)
        self.vBox.addWidget(self.grp_appearance, 0, Qt.AlignTop)

        # ── Grupo: Detección ──
        self.grp_detection = SettingCardGroup("Detección", self.container)
        self.card_cam = CameraCard(self.current_settings, self.grp_detection)
        self.card_conf = ConfidenceCard(self.current_settings, self.grp_detection)
        self.card_conf_ppe = PpeConfidenceCard(self.current_settings, self.grp_detection)
        self.grp_detection.addSettingCards(
            [self.card_cam, self.card_conf, self.card_conf_ppe]
        )
        self.vBox.addWidget(self.grp_detection, 0, Qt.AlignTop)

        # ── Grupo: Temporalidad ──
        self.grp_temporal = SettingCardGroup("Temporalidad", self.container)
        self.card_grace = GraceSpinCard(self.current_settings, self.grp_temporal)
        self.grp_temporal.addSettingCard(self.card_grace)
        self.vBox.addWidget(self.grp_temporal, 0, Qt.AlignTop)

        # ── Grupo: Alertas y hardware ──
        self.grp_alerts = SettingCardGroup("Alertas y hardware", self.container)
        self.card_tts = ToggleCard(
            FIF.MICROPHONE, "Síntesis de voz",
            "Reproducir advertencias por voz",
            checked=self.current_settings.get("tts_enabled", True),
            parent=self.grp_alerts,
        )
        self.card_relay = ToggleCard(
            FIF.BUS, "Salida serial Arduino (LED / Relé)",
            "Controlar tira LED WS2812B (pin 12) o relé ante infracciones",
            checked=self.current_settings.get("arduino_relay_enabled", False),
            parent=self.grp_alerts,
        )
        self.card_port = PortCard(self.current_settings, self.grp_alerts)
        self.card_cd = CooldownSpinCard(self.current_settings, self.grp_alerts)
        self.grp_alerts.addSettingCards(
            [self.card_tts, self.card_cd, self.card_relay, self.card_port]
        )
        self.vBox.addWidget(self.grp_alerts, 0, Qt.AlignTop)

        # ── Grupo: Base de datos ──
        self.grp_db = SettingCardGroup("Base de datos", self.container)
        from src.db import DB_PATH
        self.card_db_path = SettingCard(
            FIF.FOLDER, "Ruta de datos",
            str(DB_PATH), parent=self.grp_db,
        )
        self.btn_clear_db = PushSettingCard(
            "Limpiar BD", FIF.DELETE, "Eliminar eventos",
            "Elimina todos los eventos registrados en la base de datos",
            self.grp_db,
        )
        self.btn_clear_db.clicked.connect(self._clear_db)
        self.grp_db.addSettingCards([self.card_db_path, self.btn_clear_db])
        self.vBox.addWidget(self.grp_db, 0, Qt.AlignTop)

        # ── Botón guardar ──
        self.btn_save = PushSettingCard(
            "Guardar ajustes", FIF.SAVE, "Aplicar cambios",
            "Los ajustes se aplican en caliente al worker de video",
            self.container,
        )
        self.btn_save.clicked.connect(self._save_settings)
        self.vBox.addWidget(self.btn_save, 0, Qt.AlignTop)

        self.vBox.addSpacerItem(
            QSpacerItem(20, 20, QSizePolicy.Minimum, QSizePolicy.Expanding)
        )

    def _defaults(self):
        return {
            "theme_mode": "AUTO",
            "default_camera": "0",
            "confidence_threshold": 0.50,
            "ppe_confidence_threshold": 0.20,
            "grace_period_frames": 10,
            "tts_enabled": True,
            "tts_cooldown_seconds": 4,
            "arduino_relay_enabled": False,
            "arduino_port": default_serial_port(),
        }

    def _load_settings(self):
        if os.path.exists(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                    self.current_settings = json.load(f)
            except Exception:
                pass

    def _clear_db(self):
        try:
            from src.db import delete_eventos
            eliminados = delete_eventos()
            InfoBar.success(
                "Base de datos", f"{eliminados} eventos eliminados",
                parent=self, position=InfoBarPosition.TOP, duration=3000,
            )
        except Exception as e:
            InfoBar.error(
                "Base de datos", f"No se pudo limpiar: {e}",
                parent=self, position=InfoBarPosition.TOP, duration=4000,
            )

    def _save_settings(self):
        new = {
            "theme_mode": self.card_theme.value(),
            "default_camera": self.card_cam.value(),
            "confidence_threshold": self.card_conf.value(),
            "ppe_confidence_threshold": self.card_conf_ppe.value(),
            "grace_period_frames": self.card_grace.value(),
            "tts_enabled": self.card_tts.isChecked(),
            "tts_cooldown_seconds": self.card_cd.value(),
            "arduino_relay_enabled": self.card_relay.isChecked(),
            "arduino_port": self.card_port.value(),
        }
        self.current_settings = new
        try:
            os.makedirs(paths.CONFIG_DIR, exist_ok=True)
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(new, f, indent=2)
            InfoBar.success("Ajustes", "Guardados correctamente",
                            parent=self, position=InfoBarPosition.TOP, duration=2500)
            self.settings_changed.emit(new)
        except Exception as e:
            InfoBar.error("Ajustes", f"No se pudo guardar: {e}",
                          parent=self, position=InfoBarPosition.TOP, duration=4000)
