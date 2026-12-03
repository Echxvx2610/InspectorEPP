"""
Historial de Eventos — PyQt-Fluent-Widgets.
TableWidget (Fluent), SearchLineEdit, ComboBox, PrimaryPushButton, InfoBar.
Integrado con base de datos SQLite local (src.db).
"""

import csv
import os
import json
from datetime import date
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QBrush
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QStackedWidget,
    QHeaderView, QTableWidgetItem, QAbstractItemView
)

from qfluentwidgets import (
    CardWidget, TableWidget, SearchLineEdit, ComboBox, PrimaryPushButton,
    PushButton, BodyLabel, CaptionLabel, FluentIcon as FIF, InfoBar,
    InfoBarPosition, Dialog, isDarkTheme
)

from src import paths
from src.db import init_db, insert_evento, query_eventos, delete_eventos

DEMO_DATA = False

STATE_COLOR = {
    "Bloqueado": "#d13438",
    "Advertencia": "#9d5d00",
    "Activo": "#107c10",
}

HEADERS = ["Hora", "Cámara", "Zona", "Persona", "Infracción", "Regla", "Relé"]


def _make_table_item(text: str, color_hex: str = None) -> QTableWidgetItem:
    """Crea un QTableWidgetItem formateado, centrado y de solo lectura."""
    item = QTableWidgetItem(str(text))
    item.setTextAlignment(Qt.AlignCenter)
    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    if color_hex:
        item.setForeground(QBrush(QColor(color_hex)))
    return item


class EventsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("eventsView")
        self.records = []
        init_db()
        self._init_ui()
        self._load_zones()
        self._load_dates()
        self._load_initial_data()
        self._update_empty_state()

    def _init_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(24, 16, 24, 16)
        main.setSpacing(12)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.search_box = SearchLineEdit()
        self.search_box.setPlaceholderText("Filtrar...")
        self.search_box.setFixedWidth(200)
        self.search_box.textChanged.connect(self._apply_filter)

        self.zone_filter = ComboBox()
        self.zone_filter.addItem("Todas las zonas", userData="ALL")
        self.zone_filter.setMinimumWidth(150)
        self.zone_filter.currentIndexChanged.connect(self._apply_filter)

        self.date_filter = ComboBox()
        self.date_filter.addItem("Todas las fechas", userData="ALL")
        self.date_filter.setMinimumWidth(150)
        self.date_filter.currentIndexChanged.connect(self._apply_filter)

        btn_export = PrimaryPushButton(FIF.DOWNLOAD, "Exportar CSV")
        btn_export.clicked.connect(self._export_to_csv)

        btn_clear = PushButton(FIF.DELETE, "Limpiar")
        btn_clear.clicked.connect(self._clear_records)

        toolbar.addWidget(self.search_box)
        toolbar.addWidget(self.zone_filter)
        toolbar.addWidget(self.date_filter)
        toolbar.addStretch()
        toolbar.addWidget(btn_export)
        toolbar.addWidget(btn_clear)
        main.addLayout(toolbar)

        # Tabla Fluent
        self.table = TableWidget(self)
        self.table.setBorderVisible(True)
        self.table.setWordWrap(False)
        self.table.setCornerButtonEnabled(False)
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(HEADERS)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setBorderVisible(True)

        # Estado vacío
        self.empty_page = QWidget()
        ep = QVBoxLayout(self.empty_page)
        empty_lbl = BodyLabel("Sin registros de infracciones")
        empty_lbl.setStyleSheet("color: #8a8a8a;")
        empty_lbl.setAlignment(Qt.AlignCenter)
        ep.addStretch()
        ep.addWidget(empty_lbl)
        ep.addStretch()

        self.view_stack = QStackedWidget()
        self.view_stack.addWidget(self.table)
        self.view_stack.addWidget(self.empty_page)
        main.addWidget(self.view_stack, stretch=1)

    # ── Zonas y Fechas ──

    def _load_zones(self):
        self.zone_filter.blockSignals(True)
        self.zone_filter.clear()
        self.zone_filter.addItem("Todas las zonas", userData="ALL")
        if os.path.exists(paths.ZONES_PATH):
            try:
                with open(paths.ZONES_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                names = set()
                for cam_zones in data.values():
                    for z in cam_zones:
                        if z.get("nombre"):
                            names.add(z["nombre"])
                for name in sorted(names):
                    self.zone_filter.addItem(name, userData=name)
            except Exception:
                pass
        self.zone_filter.blockSignals(False)

    def _load_dates(self):
        self.date_filter.blockSignals(True)
        self.date_filter.clear()
        self.date_filter.addItem("Todas las fechas", userData="ALL")
        today_iso = date.today().isoformat()
        self.date_filter.addItem("Hoy", userData=today_iso)

        try:
            rows = query_eventos(limit=1000)
            seen_dates = set()
            for r in rows:
                d = r.get("fecha")
                if d and d != today_iso:
                    seen_dates.add(d)
            for d in sorted(seen_dates, reverse=True):
                self.date_filter.addItem(d, userData=d)
        except Exception:
            pass
        self.date_filter.blockSignals(False)

    def refresh_zones(self):
        self._load_zones()
        self._load_dates()

    def _load_initial_data(self):
        """Carga los registros persistidos de SQLite a la tabla."""
        try:
            rows = query_eventos(limit=500)
            for r in rows:
                self._insert_table_row(
                    r.get("hora", ""),
                    r.get("camara", ""),
                    r.get("zona", ""),
                    r.get("persona", ""),
                    r.get("infraccion", ""),
                    r.get("regla", ""),
                    r.get("rele", "")
                )
        except Exception:
            pass

    # ── Registros ──

    def _insert_table_row(self, ts, cam, zone, person, infraction, rule, relay):
        record = {
            "timestamp": ts, "cam": cam, "zone": zone,
            "person": person, "infraction": infraction,
            "rule": rule, "relay": relay
        }
        self.records.append(record)
        row = self.table.rowCount()
        self.table.insertRow(row)

        color = STATE_COLOR.get(relay)
        items = [
            _make_table_item(ts),
            _make_table_item(cam),
            _make_table_item(zone),
            _make_table_item(person),
            _make_table_item(infraction, color if relay == "Bloqueado" else None),
            _make_table_item(rule),
            _make_table_item(relay, color)
        ]

        for col, itm in enumerate(items):
            self.table.setItem(row, col, itm)

    def add_event(self, ts, cam, zone, person, infraction, rule, relay):
        # 1. Persistir en SQLite
        try:
            insert_evento(ts, cam, zone, person, infraction, rule, relay)
        except Exception as ex:
            print(f"Aviso SQLite: Error al insertar evento: {ex}")

        # 2. Reflejar en tabla UI
        self._insert_table_row(ts, cam, zone, person, infraction, rule, relay)
        self._update_empty_state()

    def _apply_filter(self):
        q = self.search_box.text().lower()
        zone_sel = self.zone_filter.currentData()
        date_sel = self.date_filter.currentData()

        if date_sel and date_sel != "ALL":
            # Recargar desde BD con filtro de fecha
            self.records.clear()
            self.table.setRowCount(0)
            try:
                rows = query_eventos(fecha=date_sel, limit=500)
                for r in rows:
                    self._insert_table_row(
                        r.get("hora", ""), r.get("camara", ""), r.get("zona", ""),
                        r.get("persona", ""), r.get("infraccion", ""),
                        r.get("regla", ""), r.get("rele", "")
                    )
            except Exception:
                pass
        elif hasattr(self, "_last_date_filter") and self._last_date_filter != "ALL":
            # Si venía de un filtro de fecha y vuelve a ALL, recargar
            self.records.clear()
            self.table.setRowCount(0)
            self._load_initial_data()

        self._last_date_filter = date_sel

        for row in range(self.table.rowCount()):
            item_zone = self.table.item(row, 2)
            zone_text = item_zone.text() if item_zone else ""
            ok_zone = zone_sel == "ALL" or zone_text == zone_sel
            row_text = " ".join(
                self.table.item(row, c).text().lower()
                for c in range(self.table.columnCount())
                if self.table.item(row, c)
            )
            ok_query = q in row_text if q else True
            self.table.setRowHidden(row, not (ok_zone and ok_query))

        self._update_empty_state()

    def _update_empty_state(self):
        any_visible = any(
            not self.table.isRowHidden(r)
            for r in range(self.table.rowCount())
        )
        self.view_stack.setCurrentIndex(0 if any_visible else 1)

    # ── Exportar / limpiar ──

    def _export_to_csv(self):
        if not self.records:
            InfoBar.info("Aviso", "Sin registros.",
                         parent=self, position=InfoBarPosition.TOP, duration=2500)
            return
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar", "reporte_epp.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(HEADERS)
                for r in self.records:
                    w.writerow([r["timestamp"], r["cam"], r["zone"], r["person"],
                                r["infraction"], r["rule"], r["relay"]])
            InfoBar.success("Exportado", f"Guardado en:\n{path}",
                            parent=self, position=InfoBarPosition.TOP, duration=3000)
        except Exception as e:
            InfoBar.error("Error", str(e),
                          parent=self, position=InfoBarPosition.TOP, duration=4000)

    def _clear_records(self):
        dlg = Dialog("Confirmar eliminación", "¿Deseas eliminar todos los registros de auditoría y base de datos?", self)
        if dlg.exec():
            try:
                delete_eventos()
            except Exception:
                pass
            self.records.clear()
            self.table.setRowCount(0)
            self._load_dates()
            self._update_empty_state()
            InfoBar.success("Historial", "Registros eliminados correctamente",
                            parent=self, position=InfoBarPosition.TOP, duration=2500)
