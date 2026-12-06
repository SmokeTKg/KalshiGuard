# Seguridad (fase 10)

Estado real, verificado, de cada punto de la sección 41 de la especificación. No es
una lista de aspiraciones: cada afirmación aquí apunta al archivo concreto que
la implementa, o explica honestamente por qué un punto no aplica a
KalshiGuard.

## Validación estricta

Toda entrada de la API pasa por Pydantic/FastAPI antes de llegar a lógica de
negocio: `app/api/decisions.py`, `app/api/markets.py` y `app/api/health.py`
declaran cada parámetro de consulta con `Query(...)` y límites explícitos
(por ejemplo `limit: int = Query(default=50, ge=1, le=200)` en
`GET /decisions/history`). Un valor fuera de rango o del tipo incorrecto nunca
llega a un repositorio: FastAPI responde `422` antes de ejecutar ninguna
consulta.

## CORS restringido

`app/main.py` configura `CORSMiddleware` con `allow_origins` limitado a
`settings.cors_origins_list` (nunca `"*"`), `allow_credentials=False` y
`allow_methods=["GET"]` — toda la API es de solo lectura (ver
`docs/AUDITORIA_SOLO_LECTURA.md`), así que no hay ningún método de escritura
que restringir de más.

## Encabezados de seguridad

`app/security/http_middleware.py::SecurityHeadersMiddleware` añade a toda
respuesta: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
`Referrer-Policy: no-referrer`, `Content-Security-Policy: default-src 'none'`
y `Cross-Origin-Resource-Policy: same-origin`. Cubierto por
`backend/tests/test_security_middleware.py`.

## Límite de tamaño de solicitudes

`app/security/http_middleware.py::RequestSizeLimitMiddleware` rechaza con
`413` cualquier solicitud cuyo encabezado `Content-Length` declare más de 16
KiB. Toda la API es `GET` sin cuerpo esperado (ver arriba); el límite es una
defensa adicional, no una restricción sobre ningún uso real.

## Tiempo máximo

- Salidas: `app/security/readonly_http_client.py::ReadOnlyHttpClient` fija un
  `timeout` de 10 segundos por defecto para toda llamada a Kalshi o Binance —
  ningún ciclo de ingesta puede quedar bloqueado indefinidamente esperando a
  un proveedor externo.
- Tareas periódicas: cada trabajo (`app/workers/ingestion_jobs.py`) corre en
  su propio ciclo de `apscheduler`: un fallo o lentitud en uno no bloquea a
  los demás ni a la API (sección 43, verificado en cada fase mediante
  ejecución en vivo contra producción real).

## Dependencias fijadas

- Backend: `backend/requirements-lock.txt` (generado con `pip freeze` sobre
  un entorno verificado) fija la versión exacta de cada paquete instalado,
  incluidas las transitivas. `pyproject.toml` mantiene rangos `>=` (correcto
  para un paquete instalable como librería), pero tanto CI
  (`.github/workflows/ci.yml`) como `backend/Dockerfile` instalan con
  `pip install ... -c requirements-lock.txt`, así que la instalación real
  siempre usa las versiones fijadas, nunca "lo último disponible ese día".
- Frontend: `frontend/package-lock.json` ya fijaba las versiones; CI ahora usa
  `npm ci` (no `npm install`) y `frontend/Dockerfile` copia el lockfile antes
  de instalar, para que la construcción de la imagen también use exactamente
  lo fijado.

## Escaneo de dependencias

- Backend: `pip-audit` (añadido a `dev` en `pyproject.toml`) corre en CI sobre
  `requirements-lock.txt`. Verificado localmente el 2026-07-23: **sin
  vulnerabilidades conocidas** sobre el conjunto de dependencias actual.
- Frontend: `npm audit --omit=dev --audit-level=high` corre en CI sobre las
  dependencias que sí se envían a producción (`react`, `react-dom`,
  `@tanstack/react-query`) — **sin vulnerabilidades** verificado localmente.
  **Excepción documentada**: `npm audit` (sin `--omit=dev`) reporta hoy una
  cadena de advisories sobre `esbuild`/`vite`/`vitest`/`vite-node`
  (`GHSA-67mh-4wv8-2f99`, "moderate": el servidor de desarrollo de Vite puede
  aceptar solicitudes de cualquier sitio web y leer la respuesta). Son
  herramientas de compilación y de pruebas — nunca se incluyen en el
  artefacto que `frontend/Dockerfile` sirve con `nginx` — y el arreglo exige
  una actualización con cambios incompatibles (`vite@8`), fuera del alcance de
  esta fase. Queda como un punto de mantenimiento futuro conocido, no oculto.

## Sin `eval` / sin ejecución de comandos derivados de entradas

Verificado por inspección: ningún uso de `eval`, `exec`, `subprocess`,
`os.system` u `os.popen` en `backend/app/`. El único código que deserializa
algo más allá de JSON es `joblib.load` sobre artefactos de modelo, cubierto
por la verificación de hash (ver más abajo).

## Sin secretos en el frontend

`frontend/src/` no contiene ninguna clave, token ni credencial: KalshiGuard no
usa autenticación de usuario ni llama directamente a Kalshi/Binance desde el
navegador (todas las llamadas externas pasan por el backend, sección 4.1).
`frontend/.dockerignore` (nuevo, fase 10) excluye `.env` de la construcción de
la imagen para que ninguna variable `VITE_*` local se filtre por accidente al
paquete servido al navegador.

## Redacción de URLs sensibles / registro sin información privada

`KalshiClient` y `BinanceClient` (fase 3) nunca envían una clave de API — usan
exclusivamente endpoints públicos sin autenticación (ver
`docs/FUENTES_DE_DATOS.md`), así que no existe ninguna URL con credenciales
que redactar. El registro estructurado (`app/logging_config.py`) no incluye
cuerpos de solicitud/respuesta completos, solo campos concretos (tickers,
marcas de tiempo, contadores); KalshiGuard no maneja datos personales de
ningún usuario (sin cuentas, sin autenticación), consistente con
`docs/PRIVACIDAD.md`.

## Control de rutas internas

Toda la superficie de la API (`app/api/decisions.py`, `markets.py`,
`health.py`) son rutas de solo lectura pensadas para un frontend propio en la
misma red del usuario (ver `docs/DESPLIEGUE.md`) — no existe ninguna ruta
administrativa, de depuración ni de ejecución. `/docs` y `/redoc`
(documentación automática de FastAPI) quedan expuestos porque KalshiGuard es
una herramienta de autoalojamiento para un único usuario, no un servicio
multiusuario expuesto públicamente (ver el aviso de despliegue en
`docs/DESPLIEGUE.md` sobre no exponerlo directamente a Internet sin un proxy
con control de acceso).

## Protección contra inyección / consultas parametrizadas

Ninguna consulta se construye concatenando texto: todos los repositorios
(`app/repositories/*.py`) usan el lenguaje de expresiones de SQLAlchemy 2
(`select(...).where(...)`), que parametriza automáticamente cada valor.
Verificado por inspección: ningún uso de `text(f"...")` ni de `.format()`
sobre una consulta SQL en todo `backend/app/`.

## Gestión segura de archivos de modelos / verificación de hash antes de cargar un modelo

`app/ml/champion_model.py::load_champion_model` calcula
`hashlib.sha256(artifact_path.read_bytes()).hexdigest()` y lo compara contra
el `artifact_hash` guardado en el registro (`trained_models`, fase 8) **antes**
de llamar a `joblib.load` (que internamente usa `pickle`, capaz de ejecutar
código arbitrario si el archivo fue modificado). Un archivo ausente o cuyo
hash no coincide nunca se carga: se registra el error
(`hash_de_artefacto_no_coincide` / `artefacto_de_modelo_no_encontrado`) y se
devuelve `NoChampionModel()`, el mismo comportamiento honesto que cuando no
hay ningún campeón. `artifact_path` nunca proviene de una entrada de usuario —
solo lo escribe `scripts/train_model.py` al registrar un candidato — así que
tampoco hay riesgo de recorrido de ruta (`path traversal`) a través de la API.
Cubierto por `backend/tests/test_champion_model.py`
(`test_returns_no_champion_model_when_artifact_hash_does_not_match`,
`test_detects_tampering_after_registration`).

**Esta era la brecha real más importante encontrada en la auditoría de la
fase 10**: la verificación de hash no existía antes de esta fase — se añadió,
se probó y se verificó aquí.

## Serialización segura

Las respuestas de la API se serializan con los mecanismos estándar de
FastAPI/Pydantic (JSON), nunca con `pickle` ni `eval`. `pickle` (vía
`joblib`) se usa exclusivamente para el artefacto de modelo entrenado, nunca
para datos de solicitud/respuesta de la API — y ese único uso está protegido
por la verificación de hash descrita arriba.

## Contenedores sin privilegios cuando sea posible

`backend/Dockerfile` crea y usa un usuario sin privilegios (`kalshiguard`,
`adduser --disabled-password`) para ejecutar `uvicorn` — nunca corre como
`root`. `frontend/Dockerfile` sirve los archivos estáticos ya construidos con
la imagen oficial `nginx:1.27-alpine`; el proceso maestro de `nginx` necesita
arrancar como `root` para enlazar el puerto 80 (comportamiento estándar de la
imagen oficial), pero sus procesos de trabajo, que sí procesan las
solicitudes, ya corren como el usuario `nginx` sin privilegios — es el
comportamiento de fábrica de la imagen, no algo que este proyecto debilitó.

## `docker-compose.yml`: puerto de PostgreSQL sin exponer al host (nuevo, fase 10)

`docker-compose.yml` exponía `5432:5432` (PostgreSQL accesible directamente
desde la máquina host, con las credenciales de ejemplo del propio archivo).
`backend` ya alcanza la base de datos por la red interna de Compose
(`db:5432`) — no hay ningún motivo para exponerla también al host, y hacerlo
solo añadía superficie de ataque real si esta pila se despliega en una
máquina con una interfaz de red pública. Se quitó el mapeo de puerto; ver
también el aviso sobre no exponer KalshiGuard directamente a Internet en
[`docs/DESPLIEGUE.md`](DESPLIEGUE.md).

## `.dockerignore` (nuevo, fase 10)

Ni `backend/` ni `frontend/` tenían un `.dockerignore` antes de esta fase.
Aunque `backend/Dockerfile` ya copiaba archivos de forma explícita (nunca
`COPY . .`), se añadió `backend/.dockerignore` como defensa en profundidad
(evita transferir `.venv/`, `data/*.db`, `.env`, etc. como contexto de
construcción). `frontend/Dockerfile` sí usa `COPY . .` en la etapa de
construcción — `frontend/.dockerignore` es la protección real ahí: sin él, un
`.env` local con variables `VITE_*` podría terminar incrustado en el paquete
JavaScript servido al navegador.

## No cargues artefactos de modelo no confiables

Ver "Verificación de hash" arriba — es la implementación directa de este
requisito.
