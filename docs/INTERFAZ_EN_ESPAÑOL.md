# Interfaz en español (fase 10, sección 47)

KalshiGuard está pensado para un usuario hispanohablante: toda la
documentación, mensajes, estados, errores y contenido de la interfaz deben
estar en español. Este documento describe las dos capas de verificación que
lo comprueban.

## 1. Pruebas de DOM renderizado (sección 45.2)

`frontend/src/tests/PaginaPrincipal.test.tsx` y
`frontend/src/tests/PaginaHistorial.test.tsx` renderizan cada página con
Testing Library y comprueban con `queryByText` que una lista de términos en
inglés (`terminosProhibidos`) **no** aparezca en el DOM final, para varios
estados de carga distintos (cargando, error, sin datos, mercado
incompatible). Esta es la verificación más fuerte: comprueba lo que un
usuario vería de verdad, no el código fuente.

## 2. Escaneo estático (`scripts/verificar_interfaz_espanol.py`, sección 47)

Complementa las pruebas anteriores revisando también archivos de contenido,
componentes, metadatos y respuestas de presentación del backend en busca de
los términos que lista la sección 47: `Loading`, `Buy`, `Sell`, `Trade`,
`Up`, `Down`, `Yes`, `No data`, `Retry`, `Settings`, `Dashboard`, `History`,
`Market closed`.

```bash
cd backend
./.venv/Scripts/python -m scripts.verificar_interfaz_espanol
```

Incluido en CI (`.github/workflows/ci.yml`, paso "Interfaz en español").

### Cómo evita falsos positivos

Un escaneo ingenuo sobre el texto fuente completo produce falsos positivos
inmediatos en este proyecto: `settings` es el nombre de la configuración
tipada en casi todo el backend (coincidiría con el término prohibido
`Settings`), y `retry` es una clave de opciones legítima de TanStack Query
(coincidiría con `Retry`). Por eso el script **solo busca dentro de
contenido que un usuario podría llegar a ver**: el contenido de literales de
cadena (`"..."`, `'...'`, `` `...` ``) y de nodos de texto JSX
(`>texto<`) — nunca identificadores de código, nombres de variable ni rutas
HTTP (`/decisions/history` está explícitamente exceptuado de la coincidencia
por su propia estructura, no por una excepción manual).

### Excepciones documentadas

Dos archivos de prueba enumeran deliberadamente términos prohibidos como
*datos* dentro de un arreglo, para comprobar su ausencia del DOM (ver punto
1) — el string literal existe en el archivo, pero nunca se muestra a un
usuario. Estas ocurrencias están exceptuadas explícitamente en
`_EXCEPCIONES` dentro del script, con el motivo documentado en el propio
código. Un fixture de prueba (`PaginaHistorial.test.tsx`) también usa el
valor literal `"YES"` para simular la respuesta cruda de la API de Kalshi
(el contrato externo, no traducido, de lo que Kalshi devuelve antes de que
KalshiGuard lo traduzca a `"SUBE"`/`"BAJA"`/`"Sí"`) — también exceptuado por
el mismo motivo: es un dato de entrada simulado, no texto mostrado.

## Límites conocidos del escaneo estático

Es un escaneo por línea con expresiones regulares, no un analizador
sintáctico completo de TypeScript/JSX — no detecta un literal de cadena que
abarque varias líneas. En la práctica, todo el contenido de interfaz real de
este proyecto (`frontend/src/content/textos.ts`,
`app/presentation/spanish_dictionary.py`) está escrito como literales de una
sola línea, así que esta limitación no ha ocultado ninguna violación real
hasta ahora. La verificación de DOM renderizado (punto 1) sigue siendo la
protección principal; este script es una capa adicional, no un reemplazo.
