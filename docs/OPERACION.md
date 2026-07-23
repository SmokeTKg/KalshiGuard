# Operación (fases 9-10)

Guía operativa para quien ejecuta KalshiGuard día a día: qué corre solo, qué
requiere una decisión humana, y cómo interpretar el estado del sistema. Para
la mecánica interna de detección de deriva, ver [`docs/DERIVA.md`](DERIVA.md).
Para instalación/arranque, ver [`docs/DESPLIEGUE.md`](DESPLIEGUE.md).

## Qué corre automáticamente

Con `ENABLE_BACKGROUND_JOBS=true` (por defecto), `app/workers/scheduler.py`
arranca seis tareas periódicas (`app/workers/ingestion_jobs.py`):
descubrimiento de mercados, cotizaciones de Kalshi, ticks y libro de Binance,
el ciclo de decisión (que ahora también calcula la deriva una vez por ciclo,
ver `docs/DERIVA.md`), y la resolución de resultados oficiales. Ninguna
entrena ni promueve modelos — eso es siempre una acción manual (ver abajo).

## Qué exige una decisión humana

### Entrenar un modelo nuevo

```bash
cd backend
./.venv/Scripts/python -m scripts.train_model --lookback-hours 96 --limit-markets 2500
```

Nunca se dispara automáticamente. El script calcula y muestra la deriva
actual al inicio de la ejecución (misma información que `GET /system/status`)
para que quien decide reentrenar tenga contexto honesto antes de hacerlo. Con
deriva `SEVERE`, cualquier candidato nuevo se rechaza automáticamente
(`decide_promotion`) sin importar sus métricas — evaluar un modelo sobre un
sistema que ya se sabe inestable no aporta una comparación confiable. Ver
[`docs/ENTRENAMIENTO.md`](ENTRENAMIENTO.md) y
[`docs/VALIDACION_MODELOS.md`](VALIDACION_MODELOS.md) para los criterios
completos de promoción.

### Revertir el campeón vigente

```bash
cd backend
./.venv/Scripts/python -m scripts.rollback_model --list
./.venv/Scripts/python -m scripts.rollback_model --to <version>
```

Retira al campeón actual y vuelve a promover una versión anterior ya
registrada, sin reentrenar nada (`ModelRegistryRepository.rollback_to`,
fase 8). Deliberadamente manual: por ejemplo, tras observar una señal de
deriva de calibración persistente en `GET /system/status`.

## Cómo leer `GET /system/status`

Es el panel de control operativo — lo mismo que muestra la sección "Estado
del sistema" del frontend:

| Campo | Qué significa |
| --- | --- |
| `kalshi_conectado` / `binance_conectado` | Si la última instantánea persistida está dentro del margen de frescura esperado (`_CONEXION_MARGEN` × el umbral de antigüedad configurado). Si aparece desconectado, revisar primero si el planificador está corriendo y si Kalshi/Binance responden. |
| `modelo` | `"VALIDACIÓN EN CURSO"` sin campeón promovido, o `"MODELO APROBADO"` con uno vigente. |
| `deriva` | `"SIN CAMBIOS RELEVANTES"` / `"CAMBIO LEVE DETECTADO"` / `"CAMBIO IMPORTANTE DETECTADO"` — ver `docs/DERIVA.md` para qué señal concreta la produjo (consultar `drift_events` para el detalle). |

## Qué hacer ante cada estado de decisión

Ver la sección 6 de [`docs/PLAN_DE_IMPLEMENTACION.md`](PLAN_DE_IMPLEMENTACION.md)
y [`docs/MODELO_DE_DECISION.md`](MODELO_DE_DECISION.md) para el significado de
cada uno de los seis estados. Ninguno es accionable directamente por
KalshiGuard — la aplicación nunca ejecuta operaciones (ver
`docs/LIMITACIONES.md` y el aviso de riesgo en el README).

## Retención y respaldo

Ver [`docs/RECUPERACION.md`](RECUPERACION.md) para la política de retención de
datos y el procedimiento de respaldo/restauración local.

## Lo que deliberadamente no existe todavía

- Una política automática de "cuándo reentrenar" — el sistema muestra la
  deriva actual, pero decidir reentrenar sigue siendo una decisión humana.
- Alertas externas (correo, Slack, etc.) — ver `docs/DERIVA.md`.
