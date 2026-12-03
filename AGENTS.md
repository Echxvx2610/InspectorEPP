# AGENTS.md — InspectorEPP (Guardián EPP)

Sistema de visión en tiempo real que verifica cumplimiento de EPP: YOLO +
ByteTrack → asociación persona↔EPP y ubicación en zona → motor de reglas
simbólico → filtro temporal (anti-parpadeo) → alertas/voz/hardware. Python 3.11,
PySide6 + qfluentwidgets, OpenCV, Ultralytics.

Todo el contenido de usuario (UI, mensajes, comentarios) va en **español**.

## Entorno y comandos

- No hay `venv/` en el repo. En esta máquina `python3` ya resuelve a Python
  3.11.15 (pyenv `env_epp`) con las deps de `requirements.txt`. Alternativa
  limpia: `python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt`
  (en Windows: `python -m venv venv` y `venv\Scripts\activate`).
- `python3 main.py` → GUI. Entrypoint real: `src/ui/app.py:MainWindow`.
  `main.py` fija `cwd` y `sys.path` a la raíz antes de importar `src.*`.
- `python3 main.py --cli --source 0 --zone GENERAL` → loop OpenCV CLI
  (legacy: polígono fijo; pide `models/ppe_yolov8.pt` y el detector cae a
  `epp_v2.pt`/`ppe_best.pt` si no existe).
- Smoke test sin pantalla ni cámara:
  `QT_QPA_PLATFORM=offscreen python3 test_run.py` → imprime
  `MainWindow initialized successfully!` y cierra el worker. Si
  `config/settings.json` tiene el Arduino activado, también verás
  `[Arduino] Aviso: no se pudo abrir /dev/ttyUSB0`: es esperado sin hardware.
- Demos: `python3 demo/pasoN_*.py` (paso1–paso9; guía en `demo/GUIA.md`).
  Salen con la tecla `s`; sin cámara usan `demo/foto_base.jpg`.
- **No hay pytest, tests, lint, typecheck, build ni CI.** No inventar comandos.

## Arquitectura (no obvia por los nombres)

- `src/detector.py` usa **dos modelos**: `models/person_coco.pt` (COCO, solo
  clase 0 `person`, con ByteTrack para IDs estables) y un modelo EPP propio
  (`models/epp_v2.pt` por defecto). No es un único detector; no "simplificarlo".
- Pipeline en `src/ui/video_worker.py` (QThread): captura → dibujar zonas →
  detección/tracking → asociación (`src/association.py`, regiones por altura)
  → zona por punto de pies, con fallback al centro del torso
  (`src/zones.py`) → reglas (`src/rule_engine.py`) → filtro temporal
  (`src/temporal.py`) → alertas/hardware. Preservar ese orden.
- `src/alert_system.py` implementa **solo voz (pyttsx3)** con cooldown. El
  relé/LED es hardware real vía `src/arduino_controller.py` (pyserial):
  protocolo ASCII `OK` / `LOCK` / `IDLE` a 9600 baudios; el sketch está en
  `arduino/guardian_epp_nano/guardian_epp_nano.ino`. Se activa con
  `arduino_relay_enabled` y `arduino_port` en Ajustes. La espera de arranque
  del Nano por DTR es no bloqueante.
- `src/ui/app.py` cablea las señales entre vistas y alimenta
  `EventsView.add_event` desde `meta["events"]`; ese método persiste en SQLite
  (`src/db.py`, `data/eventos.db`). `meta["raw"]` es el frame BGR limpio que
  usa el editor de zonas.

## Rutas y configuración

- **Importar siempre de `src/paths.py`** (`RULES_PATH`, `ZONES_PATH`,
  `CLASSES_PATH`, `SETTINGS_PATH`, `MODELS_DIR`...), ancladas a `__file__`,
  no al CWD. Nunca escribir `"config/rules.json"` o `"models/..."` a mano.
  Excepción: `src/db.py` define su propio `DB_PATH` en `data/`.
- `config/` de la raíz es la única fuente: `rules.json` (perfil → requeridos
  + mensaje), `zones.json` (`camara_N` → polígonos con `perfil`),
  `classes.json` (clase → nombre en español).
- `config/settings.json` y `data/eventos.db` **sí están trackeados en git**,
  pero son estado de ejecución: la UI los reescribe. Evitar commitear cambios
  incidentales de estos archivos.
- Renombrar un perfil en `rules_editor.py` actualiza también `zones.json`.
  Si se edita a mano, el `perfil` de cada zona debe coincidir con una clave
  de `rules.json`; si no, R0 asume "sin regla" y nunca alerta.
- No existe `src/ui/config/` (se eliminó). `src/ui/styles.py` y
  `src/ui/ui_helpers.py` son legado sin importadores; no reutilizar QSS.

## Contrato de clases (verificado en los pesos)

- Modelo EPP por defecto `models/epp_v2.pt` (y `models/best.pt`, mismo
  conjunto): `boots`, `esd_smock`, `gloves`, `helmet`, `vest`,
  `welding_mask`. `models/ppe_best.pt` añade además `glasses` y `person`.
  `models/person_coco.pt` es COCO y solo se usa la clase 0 `person`.
- Consecuencia importante: `epp_v2.pt` **no emite `glasses` ni `person`**.
  `LABORATORIO` exige `glasses`, así que con los pesos por defecto nunca se
  cumple; y sin `person_coco.pt` no hay detecciones de personas con `epp_v2`.
  Revisar qué pesos se están cargando antes de "arreglar" una alarma.
- Fallbacks del detector: PPE `model_path` → `epp_v2.pt` → `ppe_best.pt` →
  `ppe_yolov8.pt`; personas `person_coco.pt` → `yolov8n.pt` en la raíz
  (no existe). Si el modelo PPE tiene clase `person`, se usa como último
  recurso. `detector.normalizar` mapea `glass` → `glasses`.
- No modelar clases tipo "sin casco": la ausencia se deduce simbólicamente
  (persona ∧ EPP no asociado → falta).

## UI (qfluentwidgets free 1.11.3)

- Usar solo APIs free; no `pip install -U qfluentwidgets` a ciegas ni APIs
  Pro. Verificar atributos antes de usarlos. En free **no existen**:
  - Íconos `FIF.MAP`, `FIF.TIMER`, `FIF.CONNECTION`, `FIF.X` (usar
    `FIF.PIN`, `FIF.STOP_WATCH`, `FIF.BUS`...).
  - `SimpleListWidget`, `ListWidgetItem`, `EditLabel`, `HeaderViewMode`.
  - `TableWidget.headerView` (usar `horizontalHeader()`),
    `TableWidget.setCornerButtonVisible` (usar `setCornerButtonEnabled`).
  - `SettingCardGroup.addSettingRange`/`addSetting` (usar `addSettingCards`
    / `addSettingCard`).
  - `FluentWindow.navigation`: en free el atributo de instancia es
    `navigationInterface`.
- Enums de Qt desde la clase, no desde la instancia:
  `QAbstractItemView.NoEditTriggers`.
- `ComboBox` free: `addItem(text, icon=None, userData=None)` y
  `setItemData(index, value)` **sin rol**. Pasar `userData=` por keyword.
- Cada vista necesita `objectName` único para `addSubInterface`. La mayoría
  son `ScrollArea`, pero `EventsView` es `QWidget`; respetar el patrón actual.
- No llamar `initNavigation()` (no existe en `FluentWindow`); `addSubInterface`
  registra las vistas.
- Iconos: SVG/pixmaps (`src/ui/icons.py`, `assets/icons/`); sin emojis.
- Los errores no capturados se escriben en `guardian_error.log` y muestran
  un diálogo con rate-limit (`sys.excepthook` en `src/ui/app.py`).

## Modelos y git

- Los pesos están en `models/` y **sí están trackeados** pese al comentario
  de `.gitignore`. `models/best.pt` es un duplicado de `epp_v2.pt` (mismas
  clases) sin uso; `src/ui/yolov8n.pt` es otra copia suelta sin uso.
- El repo git está en la raíz de `InspectorEPP` (branch `main`, ya tiene
  commits). No asumir el `.git` de `Documents`.

## Cierre del worker

- Parar con `stop()` (`quit()` + `wait(10000)`). En Windows la apertura con
  `CAP_DSHOW` bloquea 2–6 s y un `wait` corto aborta el proceso con
  `-1073740791`; en Linux se usa `CAP_V4L2`.
- `frame_ready` es `Signal(object, object)`: `(frame_anotado | None,
  metadata: dict)`. Emitir por `_emit_frame` (protegido contra vistas ya
  destruidas). `closeEvent` también cierra Arduino, voz y detector.

## Notas

- `README.md` está desactualizado (menciona `storage.py`, `training/`,
  `tests/` y clases como `mask`). La fuente ejecutable es
  `requirements.txt` + este archivo.
- Reglas de orquestación aparte: `.agents/rules/enjambre.md`; la copia
  `.kimi-code/AGENTS.md` aclara que ese flujo solo aplica si el usuario pide
  «usa el enjambre».
- Ultralytics YOLOv8 es AGPL-3.0 (relevante si se comercializa).
