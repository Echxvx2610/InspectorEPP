"""
Persistencia SQLite de eventos del Guardián EPP.

Solo stdlib: sqlite3, pathlib, datetime.
"""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from src.paths import PROJECT_ROOT

DB_PATH: Path = PROJECT_ROOT / "data" / "eventos.db"

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS eventos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    hora TEXT NOT NULL,
    camara TEXT NOT NULL,
    zona TEXT NOT NULL,
    persona TEXT NOT NULL,
    infraccion TEXT NOT NULL,
    regla TEXT NOT NULL,
    rele TEXT NOT NULL
)
"""

_CREATE_INDEX = "CREATE INDEX IF NOT EXISTS idx_fecha ON eventos(fecha)"

_COLUMNS = ("id", "fecha", "hora", "camara", "zona", "persona",
            "infraccion", "regla", "rele")


def init_db() -> None:
    """Crea la carpeta data/ y la tabla eventos si no existen."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.execute(_CREATE_TABLE)
        conn.execute(_CREATE_INDEX)


def insert_evento(ts: str, cam: str, zone: str, person: str,
                  infraction: str, rule: str, relay: str) -> None:
    """Inserta un evento. ts puede ser 'HH:MM:SS'; fecha = date.today().isoformat()."""
    fecha = date.today().isoformat()
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.execute(
            "INSERT INTO eventos (fecha, hora, camara, zona, persona, "
            "infraccion, regla, rele) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (fecha, ts, cam, zone, person, infraction, rule, relay),
        )


def query_eventos(fecha: str | None = None,
                  zona: str | None = None,
                  texto: str | None = None,
                  limit: int = 500) -> list[dict]:
    """
    Devuelve lista de dicts con claves:
      id, fecha, hora, camara, zona, persona, infraccion, regla, rele
    Filtra por fecha exacta (YYYY-MM-DD), zona exacta y/o texto LIKE en
    cualquier columna. limit máximo de filas.
    """
    sql = f"SELECT {', '.join(_COLUMNS)} FROM eventos"
    condiciones: list[str] = []
    params: list = []

    if fecha is not None:
        condiciones.append("fecha = ?")
        params.append(fecha)
    if zona is not None:
        condiciones.append("zona = ?")
        params.append(zona)
    if texto is not None:
        condiciones.append(
            "(" + " OR ".join(f"{col} LIKE ?" for col in _COLUMNS[1:]) + ")"
        )
        params.extend([f"%{texto}%"] * (len(_COLUMNS) - 1))

    if condiciones:
        sql += " WHERE " + " AND ".join(condiciones)
    sql += " ORDER BY fecha DESC, hora DESC, id DESC LIMIT ?"
    params.append(int(limit))

    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        filas = conn.execute(sql, params).fetchall()

    return [dict(fila) for fila in filas]


def delete_eventos(fecha: str | None = None) -> int:
    """Elimina eventos de una fecha o todos si fecha=None. Devuelve filas eliminadas."""
    with sqlite3.connect(str(DB_PATH)) as conn:
        if fecha is None:
            cur = conn.execute("DELETE FROM eventos")
        else:
            cur = conn.execute("DELETE FROM eventos WHERE fecha = ?", (fecha,))
        return cur.rowcount


def get_resumen_por_dia(dias: int = 30) -> list[dict]:
    """
    Devuelve lista de dicts {fecha, total, infracciones} para los últimos `dias` días.
    infracciones = filas donde rele = 'Bloqueado'.
    """
    desde = (date.today() - timedelta(days=max(int(dias) - 1, 0))).isoformat()
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        filas = conn.execute(
            "SELECT fecha, COUNT(*) AS total, "
            "SUM(CASE WHEN rele = 'Bloqueado' THEN 1 ELSE 0 END) AS infracciones "
            "FROM eventos WHERE fecha >= ? "
            "GROUP BY fecha ORDER BY fecha DESC",
            (desde,),
        ).fetchall()

    return [dict(fila) for fila in filas]
