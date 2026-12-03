import pyttsx3
import threading
import time

class AlertSystem:
    def __init__(self):
        self.engine = None
        self._init_engine()
        self.is_speaking = False
        self.last_alert_time = 0
        self.cooldown = 4.0 # Segundos entre alertas repetidas
        self._speech_thread = None
        self._closed = False

    def _init_engine(self):
        try:
            self.engine = pyttsx3.init()
            # En Linux (espeak), fijar parámetros directamente en el driver y en engine
            # para que apliquen de inmediato y no queden solo en la cola
            spanish_voice = "roa/es-419"
            voices = self.engine.getProperty("voices")
            for v in voices:
                v_id = str(v.id).lower()
                if "es-419" in v_id or v_id == "roa/es-419":
                    spanish_voice = v.id
                    break
                elif "es" in v_id and not spanish_voice:
                    spanish_voice = v.id

            # Ajustar velocidad a un ritmo pausado y claro (140 palabras/minuto)
            target_rate = 140
            if hasattr(self.engine, "proxy") and hasattr(self.engine.proxy, "_driver"):
                try:
                    driver = self.engine.proxy._driver
                    driver.setProperty("voice", spanish_voice)
                    driver.setProperty("rate", target_rate)
                except Exception:
                    pass

            self.engine.setProperty("voice", spanish_voice)
            self.engine.setProperty("rate", target_rate)
            self.engine.setProperty("volume", 1.0)
        except Exception as e:
            print(f"Aviso TTS: No se pudo inicializar motor de voz: {e}")

    def _speak(self, message):
        if not self.engine:
            return
        try:
            self.is_speaking = True
            self.engine.say(message)
            self.engine.runAndWait()
        except Exception:
            pass
        finally:
            self.is_speaking = False

    def trigger_alert(self, message):
        """
        Lanza la alerta en un hilo separado para no bloquear el procesamiento de video.
        Aplica un cooldown para evitar que repita el mismo mensaje sin parar.
        """
        current_time = time.time()

        # Evitar sobreposición, acumulación de hilos y spam de voz
        if (not self._closed and not self.is_speaking
                and (self._speech_thread is None or not self._speech_thread.is_alive())
                and current_time - self.last_alert_time > self.cooldown):
            self.last_alert_time = current_time
            print(f"ALERTA: {message}")
            self._speech_thread = threading.Thread(
                target=self._speak, args=(message,), daemon=True
            )
            self._speech_thread.start()

    def close(self):
        self._closed = True
        if self.engine is not None:
            try:
                self.engine.stop()
            except Exception:
                pass
        if (self._speech_thread is not None
                and self._speech_thread.is_alive()
                and self._speech_thread is not threading.current_thread()):
            self._speech_thread.join(timeout=2.0)
        self.engine = None
