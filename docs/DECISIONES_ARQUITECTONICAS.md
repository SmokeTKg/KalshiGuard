# Registro de decisiones arquitectónicas

Formato: decisión, alternativas consideradas, motivo, fase en que se tomó.

## D1 — SQLite en desarrollo, PostgreSQL en Docker Compose

**Alternativas**: solo PostgreSQL (requiere Docker siempre); solo SQLite (no escala a uso continuo con escrituras concurrentes de ingesta + lecturas de la API).
**Motivo**: la sección 50 exige poder ejecutar sin depender obligatoriamente de un proveedor de pago, y la sección 12 sugiere SQLite para inicio local sencillo. SQLAlchemy 2 async + Alembic funcionan igual sobre ambos motores porque no se usa SQL específico de un dialecto en el código de aplicación.
**Fase**: 1.

## D2 — `pyproject.toml`/`package.json` dentro de cada subproyecto, no en la raíz

**Alternativas**: estructura exacta de la sección 11, con archivos también en la raíz.
**Motivo**: cada subproyecto es instalable/ejecutable de forma independiente (`pip install -e backend`, `npm install` en `frontend/`); un `pyproject.toml` raíz habría quedado vacío o duplicado. Se documenta explícitamente como la mejora permitida por la propia sección 11.
**Fase**: 1.

## D3 — `ReadOnlyHttpClient` como envoltorio que no implementa verbos de escritura

**Alternativas**: usar `httpx.AsyncClient` directamente y confiar en revisión de código; usar un decorador que intercepte verbos prohibidos.
**Motivo**: la sección 4.1 pide una protección técnica, no solo una convención. Al no definir los métodos `post`/`put`/`patch`/`delete`/`request` en la clase, un error de copiar/pegar no puede ejecutar una escritura por accidente; `__getattr__` lanza `ReadOnlyViolationError` explícitamente para esos nombres en vez de fallar con un `AttributeError` genérico, lo que deja constancia clara del motivo si alguien lo intenta.
**Fase**: 1.

## D4 — Diccionario central de textos en un módulo por lado (backend y frontend)

**Alternativas**: un único paquete de i18n compartido entre backend y frontend (p. ej. vía JSON compilado en ambos lados).
**Motivo**: por ahora el backend no envía prácticamente texto libre al frontend (los endpoints de fase 1 son de estado técnico); cuando `DecisionPresentationService` exista (fase 6), el backend será la única fuente de texto de decisión y el diccionario del frontend se limitará a textos puramente de interfaz (encabezados, aviso de riesgo, mensajes de carga/error). Introducir una dependencia compartida ahora sería especular sobre una necesidad que no existe todavía.
**Fase**: 1. Revisar en fase 6.

## D5 — APScheduler en vez de Celery/Redis para tareas periódicas

**Motivo**: la sección 12 permite "un planificador sencillo, solo si realmente se necesita"; una aplicación de un solo usuario no justifica la complejidad operativa de un broker de mensajes. Se reevaluará si el volumen de ingesta lo exige.
**Fase**: decisión registrada en fase 1, se implementa en fase 4.

## D6 — Licencia MIT

**Motivo**: proyecto personal sin restricciones de licencia impuestas por el usuario; MIT es la opción menos restrictiva y más estándar para este tipo de herramienta.
**Fase**: 1.

## D7 — No usar el libro de órdenes ni el WebSocket de Kalshi

**Hallazgo**: se verificó contra `docs.kalshi.com` (2026-07-22) que `GET /markets/{ticker}/orderbook` exige autenticación (`KALSHI-ACCESS-KEY`/`-SIGNATURE`/`-TIMESTAMP`), y que **toda** la API de WebSocket de Kalshi exige las mismas cabeceras firmadas incluso para canales nominalmente públicos como `ticker` o `trade`.
**Alternativas consideradas**: (a) generar una clave de API de Kalshi restringida a lectura y usarla solo para estos dos endpoints; (b) omitirlos por completo.
**Motivo de la decisión**: la sección 9.1 de la especificación dice explícitamente "No uses endpoints privados", y la sección 4.1 limita los clientes de datos a "solicitudes públicas de lectura". Kalshi no ofrece una clave de API con permisos reducidos solo para lectura de mercado — cualquier clave generada autentica la cuenta completa. Usarla, aunque solo se llamara a endpoints de lectura, iría contra la letra de la sección 9.1. Se optó por (b): KalshiGuard usa exclusivamente el mejor bid/ask (disponible en la respuesta pública de `GET /markets`) en vez del libro completo, y sondeo REST en vez de WebSocket para Kalshi. Ver `docs/FUENTES_DE_DATOS.md` y `docs/LIMITACIONES.md`.
**Fase**: 3.

## D8 — Umbrales estructurados de Kalshi tienen prioridad sobre el análisis de texto

**Hallazgo**: los mercados reales de la serie `KXBTC` inspeccionados siempre traen `strike_type` + `floor_strike`/`cap_strike` estructurados; el texto de `rules_primary` es human-readable pero redundante con esos campos.
**Motivo**: usar el campo estructurado es estrictamente más confiable que parsear texto libre (confianza 1.0 vs. heurística). `MarketDirectionInterpreter` (fase 2) ya estaba diseñado para esta prioridad antes de conectar el cliente real; la fase 3 solo confirmó que el caso común de producción efectivamente toma ese camino.
**Fase**: 2 (diseño) / 3 (confirmado contra datos reales).

## D9 — `UTCDateTime`: un tipo de columna propio en vez de `DateTime(timezone=True)` directo

**Hallazgo**: ejecutando `build_feature_vector` con datos reales leídos de la base de datos (fase 5), Python lanzó `TypeError: can't compare offset-naive and offset-aware datetimes`. Causa raíz: SQLite no conserva el desplazamiento de zona horaria de un `datetime` al leerlo de vuelta (lo devuelve "naive"), a diferencia de PostgreSQL. Como SQLite es el motor por defecto (decisión D1), esto habría afectado a cualquier fase futura que comparara un timestamp persistido contra un `datetime.now(UTC)` recién creado — el motor de decisión (fase 6), la resolución de resultados (fase 7) y la evaluación (fase 8), todas iban a necesitar hacerlo.
**Alternativas consideradas**: (a) normalizar manualmente (`.replace(tzinfo=UTC)`) en cada punto de consumo que lee un timestamp de la base de datos; (b) un tipo de columna propio que garantice la normalización una sola vez, en la capa de persistencia.
**Motivo de la decisión**: (a) es frágil — depende de que cada desarrollador futuro (incluyéndome a mí mismo en las fases 6-9) recuerde hacerlo en cada sitio, y un solo olvido reintroduce el mismo error. Se optó por (b): `app/models/types.py::UTCDateTime`, un `TypeDecorator` sobre `DateTime(timezone=True)` que normaliza a UTC tanto al escribir (`process_bind_param`) como al leer (`process_result_value`), sin importar si el valor de entrada era "naive" o "aware", ni qué motor de base de datos esté detrás. No requiere una migración porque el tipo físico de columna no cambia. Aplicado retroactivamente a los ocho modelos existentes.
**Fase**: 5 (encontrado y corregido).
