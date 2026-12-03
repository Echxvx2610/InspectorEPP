"""
Pantalla de Monitoreo en Tiempo Real — PyQt-Fluent-Widgets.
CardWidget, ComboBox, PushButton, InfoBadge (chips de estado), BodyLabel/CaptionLabel.
"""

import cv2
from PySide6.QtCore import Qt, Slot, Signal, QRect
from PySide6.QtGui import QImage, QPixmap, QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QSizePolicy, QGridLayout, QFileDialog, QStackedWidget, QInputDialog,
    QScrollArea
)

from qfluentwidgets import (
    CardWidget, ComboBox, PushButton, PrimaryPushButton, BodyLabel,
    CaptionLabel, SubtitleLabel, StrongBodyLabel, ScrollArea,
    InfoBadge, InfoBadgePosition, FluentIcon as FIF,
    FluentSystemColor, isDarkTheme
)

from src.ui.icons import (
    pixmap_check, pixmap_x, pixmap_dot, pixmap_camera_off
)


class VideoLabel(QLabel):
    """Visor de video responsivo o pantalla de espera si no hay cámara."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(480, 320)
        self._current_pixmap = None
        self._no_camera_message = "Cámara no disponible"
        self.apply_theme()

    def apply_theme(self):
        """Adapta el fondo de espera al tema claro/oscuro actual."""
        background = "#0c0d0e" if isDarkTheme() else "#e9e9e9"
        self.setStyleSheet(
            f"background-color: {background}; border-radius: 8px;"
        )
        if self._current_pixmap is None:
            self._update_display()

    def set_frame(self, frame_bgr):
        if frame_bgr is None:
            self._current_pixmap = None
            self._update_display()
            return
        h, w, ch = frame_bgr.shape
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        qimg = QImage(frame_rgb.data, w, h, ch * w, QImage.Format_RGB888)
        self._current_pixmap = QPixmap.fromImage(qimg)
        self._update_display()

    def set_no_camera(self, message="Cámara no disponible"):
        self._no_camera_message = message
        self._current_pixmap = None
        self._update_display()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_display()

    def _update_display(self):
        w = max(self.width(), 480)
        h = max(self.height(), 320)

        if self._current_pixmap and not self._current_pixmap.isNull():
            scaled = self._current_pixmap.scaled(
                self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self.setPixmap(scaled)
            return

        dark = isDarkTheme()
        placeholder = QPixmap(w, h)
        placeholder.fill(QColor("#0d0f12" if dark else "#f3f3f3"))
        painter = QPainter(placeholder)
        painter.setRenderHint(QPainter.Antialiasing)

        icon_size = 48
        cam_pixmap = pixmap_camera_off(
            color="#4b5563" if dark else "#8a8a8a", size=icon_size
        )
        ix = (w - icon_size) // 2
        iy = (h - icon_size) // 2 - 18
        painter.drawPixmap(ix, iy, cam_pixmap)

        painter.setPen(QColor("#9ca3af" if dark else "#4b5563"))
        font = QFont("Segoe UI", 11)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(QRect(0, iy + icon_size + 14, w, 22),
                         Qt.AlignCenter, self._no_camera_message)

        painter.setPen(QColor("#6b7280" if dark else "#6f7378"))
        painter.setFont(QFont("Segoe UI", 9))
        painter.drawText(QRect(0, iy + icon_size + 36, w, 20),
                         Qt.AlignCenter,
                         "Conecte un dispositivo o seleccione otra fuente")
        painter.end()
        self.setPixmap(placeholder)


class StatusBadge(QWidget):
    """Equivalente Fluent del StatusChip: [● texto] usando InfoBadge."""

    def __init__(self, text="", state="idle", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 5, 14, 5)
        lay.setSpacing(8)

        self.badge = InfoBadge.error(text) if state == "bad" else (
            InfoBadge.success(text) if state == "ok" else (
                InfoBadge.warning(text) if state == "warn" else InfoBadge.info(text)
            )
        )
        lay.addWidget(self.badge)
        self._last = (text, state)

    def set_status(self, text, state):
        if (text, state) == self._last:
            return  # sin cambios: no recrear el widget
        self._last = (text, state)
        lay = self.layout()
        lay.removeWidget(self.badge)
        self.badge.deleteLater()
        if state == "bad":
            self.badge = InfoBadge.error(text)
        elif state == "ok":
            self.badge = InfoBadge.success(text)
        elif state == "warn":
            self.badge = InfoBadge.warning(text)
        else:
            self.badge = InfoBadge.info(text)
        lay.addWidget(self.badge)


class EventCard(QWidget):
    """Tarjeta de un evento reciente: icono de estado, zona/persona,
    infracción y hora."""

    def __init__(self, ts, zone, person, infraction, is_blocked, parent=None):
        super().__init__(parent)
        self._key = (ts, zone, person, infraction, bool(is_blocked))
        self.is_blocked = bool(is_blocked)
        self.setAttribute(Qt.WA_StyledBackground, True)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(8)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.icon_lbl)

        title = StrongBodyLabel(f"{zone} · Persona {person}")
        lay.addWidget(title)
        lay.addStretch()

        infraction_lbl = CaptionLabel(str(infraction))
        lay.addWidget(infraction_lbl)

        ts_lbl = CaptionLabel(str(ts))
        lay.addWidget(ts_lbl)

        self.apply_theme()

    def _color(self):
        if self.is_blocked:
            return FluentSystemColor.CRITICAL_FOREGROUND.color().name()
        return FluentSystemColor.SUCCESS_FOREGROUND.color().name()

    def apply_theme(self):
        """Actualiza fondo y borde semántico sin fijar un tema."""
        color = self._color()
        background = "#2b2b2b" if isDarkTheme() else "#fafafa"
        self.setStyleSheet(
            f"background-color: {background};"
            f"border-left: 3px solid {color};"
            f"border-radius: 4px;"
            f"padding: 6px;"
        )
        icon = pixmap_x if self.is_blocked else pixmap_check
        self.icon_lbl.setPixmap(icon(color=color, size=16))


class MonitorView(ScrollArea):
    camera_changed = Signal(object, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("monitorView")
        self.setWidgetResizable(True)
        self._current_metadata = {}

        container = QWidget()
        self.vBoxLayout = QVBoxLayout(container)
        self.vBoxLayout.setContentsMargins(24, 16, 24, 16)
        self.vBoxLayout.setSpacing(12)
        self.setWidget(container)
        # Deja ver el fondo del tema (oscuro/claro) en vez del gris por defecto
        # del viewport de QScrollArea, que ignora los temas de qfluentwidgets.
        self.enableTransparentBackground()
        self._px_cache = {}
        self._init_ui()

    def _init_ui(self):
        # ── Toolbar ──
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        toolbar.addWidget(BodyLabel("Fuente"))
        self.cam_combo = ComboBox()
        self.cam_combo.addItem("Cámara 0", userData=0)
        self.cam_combo.addItem("Cámara 1", userData=1)
        self.cam_combo.addItem("Cámara 2", userData=2)
        self.cam_combo.addItem("Archivo de video", userData="FILE")
        self.cam_combo.addItem("Imagen estática", userData="IMAGE")
        self.cam_combo.addItem("Cámara IP (URL)", userData="URL")
        self._last_url = "http://192.168.0.5:8080/video"
        self.cam_combo.setCurrentIndex(0)
        self.cam_combo.setMinimumWidth(170)
        self.cam_combo.currentIndexChanged.connect(self._on_camera_select)

        self.chip_fps = StatusBadge("-- fps", "idle")
        self.chip_signal = StatusBadge("Sin señal", "bad")
        self.chip_relay = StatusBadge("Relé inactivo", "idle")

        self.btn_pause = PushButton(FIF.PAUSE, "Pausar")
        self.btn_pause.setMinimumWidth(110)
        self.btn_pause.clicked.connect(self._toggle_pause)
        self._is_paused = False

        # Botón para cargar imagen directamente desde la toolbar
        self.btn_load_image = PushButton(FIF.PHOTO, "Cargar imagen")
        self.btn_load_image.setMinimumWidth(130)
        self.btn_load_image.clicked.connect(self._open_image_dialog)

        toolbar.addWidget(self.cam_combo)
        toolbar.addStretch()
        toolbar.addWidget(self.chip_fps)
        toolbar.addWidget(self.chip_signal)
        toolbar.addWidget(self.chip_relay)
        toolbar.addWidget(self.btn_load_image)
        toolbar.addWidget(self.btn_pause)
        self.vBoxLayout.addLayout(toolbar)

        # ── Video + panel lateral ──
        content = QHBoxLayout()
        content.setSpacing(16)

        self.video_view = VideoLabel()
        content.addWidget(self.video_view, stretch=3)

        panel = CardWidget()
        panel.setMinimumWidth(260)
        panel.setMaximumWidth(300)
        p = QVBoxLayout(panel)
        p.setContentsMargins(18, 18, 18, 18)
        p.setSpacing(12)

        p.addWidget(CaptionLabel("Zona activa"))
        self.zone_name_lbl = SubtitleLabel("GENERAL")
        p.addWidget(self.zone_name_lbl)

        # Estado
        self.state_icon_lbl = QLabel()
        self.state_icon_lbl.setPixmap(self._px("dot", 20))
        self.state_icon_lbl.setFixedSize(20, 20)
        self.state_icon_lbl.setAlignment(Qt.AlignCenter)
        self.state_text_lbl = StrongBodyLabel("En espera")
        state_row = QHBoxLayout()
        state_row.setSpacing(6)
        state_row.addWidget(self.state_icon_lbl)
        state_row.addWidget(self.state_text_lbl)
        state_row.addStretch()
        p.addLayout(state_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        p.addWidget(sep)

        # Selector de persona
        self.person_combo = ComboBox()
        self.person_combo.setMinimumWidth(200)
        self.person_combo.currentIndexChanged.connect(self._on_person_selected)
        p.addWidget(self.person_combo)

        # Checklist EPP
        self.ppe_items = {
            "helmet": self._make_ppe_row("Casco"),
            "vest": self._make_ppe_row("Chaleco"),
            "glasses": self._make_ppe_row("Lentes"),
            "boots": self._make_ppe_row("Botas"),
            "esd_smock": self._make_ppe_row("Bata ESD"),
        }
        for row_widget, _, _ in self.ppe_items.values():
            p.addWidget(row_widget)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        p.addWidget(sep2)

        p.addWidget(CaptionLabel("Regla evaluada"))
        self.rule_detail_lbl = BodyLabel("Sin señal de video")
        self.rule_detail_lbl.setWordWrap(True)
        p.addWidget(self.rule_detail_lbl)

        metrics = QGridLayout()
        metrics.setSpacing(4)
        metrics.addWidget(CaptionLabel("Personas"), 0, 0)
        self.val_p_count = SubtitleLabel("0")
        metrics.addWidget(self.val_p_count, 1, 0)
        metrics.addWidget(CaptionLabel("Infracciones"), 0, 1)
        self.val_v_count = SubtitleLabel("0")
        metrics.addWidget(self.val_v_count, 1, 1)
        p.addLayout(metrics)

        p.addStretch()
        content.addWidget(panel, stretch=1)
        self.vBoxLayout.addLayout(content, stretch=1)

        # ── Log de eventos recientes con tarjetas ──
        log_header = QHBoxLayout()
        log_header.addWidget(BodyLabel("Eventos recientes"))
        log_header.addStretch()
        btn_clear = PushButton("Limpiar")
        btn_clear.setMinimumWidth(80)
        btn_clear.clicked.connect(self._clear_logs)
        log_header.addWidget(btn_clear)
        self.vBoxLayout.addLayout(log_header)

        self.log_card = CardWidget()
        self.log_card.setMinimumHeight(120)
        self.log_card.setMaximumHeight(180)
        log_card_lay = QVBoxLayout(self.log_card)
        log_card_lay.setContentsMargins(8, 8, 8, 8)

        self.log_scroll = QScrollArea()
        self.log_scroll.setWidgetResizable(True)
        self.log_scroll.setFrameShape(QFrame.NoFrame)
        self.log_scroll.setStyleSheet("QScrollArea { background: transparent; }")

        self.log_container = QWidget()
        self.log_container.setStyleSheet("background: transparent;")
        self.log_layout = QVBoxLayout(self.log_container)
        self.log_layout.setContentsMargins(0, 0, 0, 0)
        self.log_layout.setSpacing(6)
        self.log_layout.addStretch()
        self.log_scroll.setWidget(self.log_container)

        log_card_lay.addWidget(self.log_scroll)
        self.vBoxLayout.addWidget(self.log_card)
        self._event_cards = []

    def _make_ppe_row(self, label_text):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        icon_lbl = QLabel()
        self._set_icon(icon_lbl, "dot", 14)
        icon_lbl.setFixedSize(16, 16)
        icon_lbl.setAlignment(Qt.AlignCenter)
        text_lbl = BodyLabel(label_text)
        status_lbl = BodyLabel("--")
        h.addWidget(icon_lbl)
        h.addWidget(text_lbl)
        h.addStretch()
        h.addWidget(status_lbl)
        return (w, icon_lbl, status_lbl)

    # ── Iconos con caché ──

    def _px(self, kind, size):
        key = (kind, size, isDarkTheme())
        px = self._px_cache.get(key)
        if px is None:
            fn = {"check": pixmap_check, "x": pixmap_x, "dot": pixmap_dot}[kind]
            if kind == "check":
                color = FluentSystemColor.SUCCESS_FOREGROUND.color().name()
            elif kind == "x":
                color = FluentSystemColor.CRITICAL_FOREGROUND.color().name()
            else:
                color = "#9a9a9a" if isDarkTheme() else "#8a8a8a"
            px = fn(color=color, size=size)
            self._px_cache[key] = px
        return px

    def _set_icon(self, label, kind, size):
        """Cambia el icono solo si realmente cambió el estado."""
        if getattr(label, "_icon_kind", None) == kind:
            return
        label._icon_kind = kind
        label.setPixmap(self._px(kind, size))

    def refresh_theme(self):
        """Reaplica los colores propios tras cambiar de tema."""
        self.video_view.apply_theme()
        for card in self._event_cards:
            card.apply_theme()
        self._px_cache.clear()
        for _, icon_lbl, _ in self.ppe_items.values():
            icon_lbl._icon_kind = None
        self.state_icon_lbl._icon_kind = None
        meta = self._current_metadata
        if meta.get("camera_available", False):
            kind = "check" if meta.get("global_safe", True) else "x"
        else:
            kind = "dot"
        self._set_icon(self.state_icon_lbl, kind, 20)
        self._update_person_telemetry()

    # ── Slots ──

    def _open_image_dialog(self):
        """Abre el diálogo de selección de imagen directamente."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen para evaluar", "",
            "Imágenes (*.jpg *.jpeg *.png *.bmp *.tiff *.tif *.webp);;"
            "Todos los archivos (*.*)"
        )
        if file_path:
            idx = self.cam_combo.findData("IMAGE")
            if idx >= 0:
                self.cam_combo.blockSignals(True)
                self.cam_combo.setCurrentIndex(idx)
                self.cam_combo.blockSignals(False)
            self.chip_signal.set_status("Imagen estática", "warn")
            self.chip_fps.set_status("-- fps", "idle")
            self.camera_changed.emit(file_path, False)

    def _on_camera_select(self, index):
        data = self.cam_combo.itemData(index)
        if data == "FILE":
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Seleccionar archivo de video", "",
                "Archivos de video (*.mp4 *.avi *.mkv *.mov);;Todos los archivos (*.*)"
            )
            if file_path:
                self.camera_changed.emit(file_path, False)
            else:
                self.cam_combo.blockSignals(True)
                self.cam_combo.setCurrentIndex(0)
                self.cam_combo.blockSignals(False)
        elif data == "IMAGE":
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Seleccionar imagen para evaluar", "",
                "Imágenes (*.jpg *.jpeg *.png *.bmp *.tiff *.tif *.webp);;"
                "Todos los archivos (*.*)"
            )
            if file_path:
                self.chip_signal.set_status("Imagen estática", "warn")
                self.chip_fps.set_status("-- fps", "idle")
                self.camera_changed.emit(file_path, False)
            else:
                self.cam_combo.blockSignals(True)
                self.cam_combo.setCurrentIndex(0)
                self.cam_combo.blockSignals(False)
        elif data == "URL":
            url, ok = QInputDialog.getText(
                self, "Cámara IP", "URL del stream:", text=self._last_url
            )
            url = url.strip()
            if ok and url:
                self._last_url = url
                self.camera_changed.emit(url, False)
            else:
                self.cam_combo.blockSignals(True)
                self.cam_combo.setCurrentIndex(0)
                self.cam_combo.blockSignals(False)
        else:
            self.camera_changed.emit(data, False)

    def set_source_index(self, source):
        """Sincroniza el combo con un source externo sin re-emitir."""
        idx = self.cam_combo.findData(int(source) if isinstance(source, str) and source.isdigit() else source)
        if idx is not None and idx >= 0:
            self.cam_combo.blockSignals(True)
            self.cam_combo.setCurrentIndex(idx)
            self.cam_combo.blockSignals(False)

    def _toggle_pause(self):
        self._is_paused = not self._is_paused
        if self._is_paused:
            self.btn_pause.setText("Reanudar")
            self.btn_pause.setIcon(FIF.PLAY)
        else:
            self.btn_pause.setText("Pausar")
            self.btn_pause.setIcon(FIF.PAUSE)

    def _clear_logs(self):
        for card in self._event_cards:
            self.log_layout.removeWidget(card)
            card.deleteLater()
        self._event_cards.clear()

    def add_log_event(self, ts, zone, person, infraction, relay_blocked):
        """Inserta una tarjeta de evento al principio de la lista."""
        card = EventCard(ts, zone, person, infraction, relay_blocked, self.log_container)
        self.log_layout.insertWidget(0, card)
        self._event_cards.insert(0, card)
        while len(self._event_cards) > 30:
            oldest = self._event_cards.pop()
            self.log_layout.removeWidget(oldest)
            oldest.deleteLater()
        self.log_scroll.verticalScrollBar().setValue(0)

    @Slot(object, object)
    def update_frame(self, frame, metadata):
        self._current_metadata = metadata
        camera_available = metadata.get("camera_available", True)
        status = metadata.get("status", "")

        if not camera_available or frame is None:
            status_text = status or "Cámara no disponible"
            self.video_view.set_no_camera(status_text)
            self.chip_fps.set_status("-- fps", "idle")
            if "imagen" not in self.chip_signal._last[0].lower():
                self.chip_signal.set_status("Sin señal", "bad")
            self.chip_relay.set_status("Relé inactivo", "idle")
            self._set_icon(self.state_icon_lbl, "dot", 20)
            self.state_text_lbl.setText("Sin señal")
            self.val_p_count.setText("0")
            self.val_v_count.setText("0")
            self.rule_detail_lbl.setText("Cámara no detectada o desconectada.")
            return

        self.video_view.set_frame(frame)

        fps = metadata.get("fps", 0.0)
        if status == "Imagen evaluada":
            self.chip_fps.set_status("Imagen", "idle")
            self.chip_signal.set_status("Imagen estática", "warn")
        else:
            self.chip_fps.set_status(f"{fps:.0f} fps", "ok")
            self.chip_signal.set_status("Transmisión activa", "ok")

        global_safe = metadata.get("global_safe", True)
        relay_blocked = metadata.get("relay_blocked", False)

        if global_safe:
            self._set_icon(self.state_icon_lbl, "check", 20)
            self.state_text_lbl.setText("Conforme")
        else:
            self._set_icon(self.state_icon_lbl, "x", 20)
            self.state_text_lbl.setText("Incumplimiento")

        if relay_blocked:
            self.chip_relay.set_status("Relé bloqueado", "bad")
        else:
            self.chip_relay.set_status("Relé activo", "ok")

        persons = metadata.get("persons", [])
        self.val_p_count.setText(str(len(persons)))
        violations = sum(1 for p in persons if not p.get("is_safe", True))
        self.val_v_count.setText(str(violations))

        current_ids = [p["id"] for p in persons]
        combo_ids = [self.person_combo.itemData(i) for i in range(self.person_combo.count())]
        if current_ids != combo_ids:
            self.person_combo.blockSignals(True)
            prev = self.person_combo.currentData()
            self.person_combo.clear()
            for p in persons:
                self.person_combo.addItem(
                    f"Persona #{p['id']}  ({p.get('zone', '')})",
                    userData=p["id"]
                )
            idx = self.person_combo.findData(prev)
            if idx >= 0:
                self.person_combo.setCurrentIndex(idx)
            self.person_combo.blockSignals(False)

        self._update_person_telemetry()

        # Agregar eventos estructurados a las tarjetas del log
        for ev in metadata.get("events", []):
            ts = ev.get("ts", "")
            zone = ev.get("zone", "GENERAL")
            person = ev.get("person", "--")
            infraction = ev.get("infraction", "Incumplimiento")
            blocked = ev.get("relay") == "Bloqueado"
            self.add_log_event(ts, zone, person, infraction, blocked)

    def _on_person_selected(self, index):
        self._update_person_telemetry()

    def _update_person_telemetry(self):
        p_id = self.person_combo.currentData()
        persons = self._current_metadata.get("persons", [])
        target = next((p for p in persons if p["id"] == p_id), None)
        target = target or (persons[0] if persons else None)

        if not target:
            active_z = self._current_metadata.get("active_zone", "GENERAL")
            self.zone_name_lbl.setText(active_z)
            self.rule_detail_lbl.setText("Sin personas detectadas en cuadro.")
            for _, icon_lbl, status_lbl in self.ppe_items.values():
                self._set_icon(icon_lbl, "dot", 14)
                status_lbl.setText("--")
            return

        self.zone_name_lbl.setText(target.get("zone", "GENERAL"))
        present = target.get("present_ppe", [])
        missing = target.get("missing_ppe", [])

        for ppe_key, (_, icon_lbl, status_lbl) in self.ppe_items.items():
            if ppe_key in present:
                self._set_icon(icon_lbl, "check", 14)
                status_lbl.setText("Detectado")
            elif ppe_key in missing:
                self._set_icon(icon_lbl, "x", 14)
                status_lbl.setText("Faltante")
            else:
                self._set_icon(icon_lbl, "dot", 14)
                status_lbl.setText("N/A")

        self.rule_detail_lbl.setText(target.get("rule", "Sin regla activa."))
