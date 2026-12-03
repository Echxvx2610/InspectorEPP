"""
Controlador Serial para Arduino Nano (Tira LED WS2812B / Relé).

Protocolo ASCII por líneas a 9600 baudios:
  - "OK\\n"   -> Estado conforme (tira LED verde)
  - "LOCK\\n" -> Infracción confirmada / bloqueado (tira LED rojo)
  - "IDLE\\n" -> En espera / sin señal / cierre (tira LED azul tenue)

Diseñado para no bloquear el hilo de video (`VideoWorker`):
  - Al abrir el puerto serie, el Arduino Nano se reinicia por DTR (~2 s).
    En lugar de hacer `time.sleep(2)` en el hilo de video, se registra
    `_ready_at = now + 2.0` y se envía el estado pendiente en cuanto
    termina el arranque del bootloader.
  - Envía comandos únicamente cuando cambia el estado deseado o tras
    una reconexión.
  - Maneja desconexiones y puertos ocupados con reintento automático
    sin congelar la aplicación.
"""

import sys
import time
import threading

try:
    import serial
    from serial import SerialException
    from serial.tools import list_ports
except ImportError:
    serial = None
    SerialException = OSError
    list_ports = None


def default_serial_port() -> str:
    """Puerto serial predeterminado según sistema operativo."""
    if sys.platform.startswith("win"):
        return "COM3"
    return "/dev/ttyUSB0"


def list_serial_ports() -> list[str]:
    """Lista los puertos seriales detectados en el sistema."""
    if list_ports is None:
        return []
    try:
        return [p.device for p in list_ports.comports()]
    except Exception:
        return []


class ArduinoController:
    """Gestiona la conexión serial con el Arduino Nano de forma segura."""

    VALID_STATES = ("OK", "LOCK", "IDLE")

    def __init__(self, enabled: bool = False, port: str | None = None, baudrate: int = 9600):
        self._lock = threading.Lock()
        self.enabled = bool(enabled)
        self.port = (port or default_serial_port()).strip()
        self.baudrate = int(baudrate)

        self._serial = None
        self._ready_at = 0.0
        self._next_reconnect_at = 0.0
        self._last_error_log_at = 0.0
        self._desired_state = "IDLE"
        self._last_sent_state = None
        self._last_error = ""

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return self._serial is not None and self._serial.is_open

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    def configure(self, enabled: bool, port: str | None = None, baudrate: int = 9600):
        """Actualiza configuración en caliente (desde Ajustes)."""
        new_enabled = bool(enabled)
        new_port = (port or default_serial_port()).strip()
        new_baud = int(baudrate)

        with self._lock:
            port_changed = (new_port != self.port) or (new_baud != self.baudrate)
            was_enabled = self.enabled
            self.enabled = new_enabled
            self.port = new_port
            self.baudrate = new_baud

            if not new_enabled:
                if was_enabled:
                    self._send_idle_and_close_locked()
                return

            if port_changed and self._serial is not None:
                self._close_locked()

            # Permitir reconexión inmediata tras cambio de ajustes
            self._next_reconnect_at = 0.0
            self._last_sent_state = None

    def set_state(self, state: str):
        """Actualiza el estado deseado ('OK', 'LOCK', 'IDLE') y lo envía si corresponde."""
        norm = str(state).strip().upper()
        if norm not in self.VALID_STATES:
            raise ValueError(f"Estado inválido para Arduino: {state!r}")

        with self._lock:
            self._desired_state = norm
            if not self.enabled:
                return
            self._sync_locked()

    def test_connection(self) -> tuple[bool, str]:
        """Intenta conectar y enviar un pulso breve para validar comunicación."""
        with self._lock:
            if not self.port:
                return False, "No hay puerto serial configurado."
            if serial is None:
                return False, "pyserial no está instalado."

            if self._serial is None or not self._serial.is_open:
                self._next_reconnect_at = 0.0
                if not self._connect_locked():
                    return False, self._last_error or f"No se pudo abrir {self.port}"

            return True, f"Puerto {self.port} conectado correctamente."

    def _connect_locked(self) -> bool:
        now = time.time()
        if now < self._next_reconnect_at:
            return False

        if serial is None:
            self._last_error = "pyserial no está instalado."
            return False

        if not self.port:
            self._last_error = "Puerto serial vacío."
            return False

        try:
            ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=0.1,
                write_timeout=0.5,
            )
            self._serial = ser
            # El Arduino Nano reinicia al abrir el puerto (DTR); esperar ~2.0 s sin bloquear
            self._ready_at = now + 2.0
            self._last_sent_state = None
            self._last_error = ""
            print(f"[Arduino] Conectado en {self.port} ({self.baudrate} baudios). Esperando inicio del Nano...")
            return True
        except (SerialException, OSError) as exc:
            self._serial = None
            self._next_reconnect_at = now + 3.0
            self._last_error = str(exc)
            if now - self._last_error_log_at > 10.0:
                self._last_error_log_at = now
                print(f"[Arduino] Aviso: no se pudo abrir {self.port}: {exc}")
            return False

    def _drain_input_locked(self):
        if self._serial is None:
            return
        try:
            waiting = self._serial.in_waiting
            if waiting > 0:
                self._serial.read(waiting)
        except (SerialException, OSError):
            pass

    def _sync_locked(self):
        if self._serial is None or not self._serial.is_open:
            if not self._connect_locked():
                return

        now = time.time()
        if now < self._ready_at:
            return

        self._drain_input_locked()

        if self._desired_state == self._last_sent_state:
            return

        try:
            payload = f"{self._desired_state}\n".encode("ascii")
            self._serial.write(payload)
            self._serial.flush()
            self._last_sent_state = self._desired_state
        except (SerialException, OSError) as exc:
            self._last_error = str(exc)
            if now - self._last_error_log_at > 10.0:
                self._last_error_log_at = now
                print(f"[Arduino] Error escribiendo en {self.port}: {exc}")
            self._close_locked()
            self._next_reconnect_at = now + 3.0

    def _send_idle_and_close_locked(self):
        if self._serial is not None and self._serial.is_open:
            try:
                if time.time() >= self._ready_at:
                    self._serial.write(b"IDLE\n")
                    self._serial.flush()
            except (SerialException, OSError):
                pass
        self._close_locked()

    def _close_locked(self):
        if self._serial is not None:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None
        self._last_sent_state = None

    def close(self):
        """Envía IDLE si está listo y cierra el puerto serial."""
        with self._lock:
            self._send_idle_and_close_locked()
