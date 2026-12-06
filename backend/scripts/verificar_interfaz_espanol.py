"""Verifica que la interfaz de KalshiGuard sea consistentemente en español
(sección 47 de la especificación).

Es un escaneo estático de texto, complementario a las pruebas de la sección
45.2 que ya comprueban el DOM renderizado (`frontend/src/tests/*.test.tsx`,
`terminosProhibidos` + `queryByText`) — esas pruebas son la verificación más
fuerte de lo que un usuario ve de verdad; este script existe para revisar
también los archivos de contenido, componentes, metadatos y respuestas de
presentación del backend en busca de términos en inglés que no deberían
llegar a la interfaz.

Uso:

    cd backend
    ./.venv/Scripts/python -m scripts.verificar_interfaz_espanol
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_ARCHIVOS_A_REVISAR = [
    _REPO_ROOT / "frontend" / "src" / "content" / "textos.ts",
    _REPO_ROOT / "frontend" / "src" / "pages" / "PaginaPrincipal.tsx",
    _REPO_ROOT / "frontend" / "src" / "pages" / "PaginaHistorial.tsx",
    _REPO_ROOT / "frontend" / "src" / "app" / "App.tsx",
    _REPO_ROOT / "frontend" / "src" / "main.tsx",
    _REPO_ROOT / "frontend" / "src" / "tests" / "PaginaPrincipal.test.tsx",
    _REPO_ROOT / "frontend" / "src" / "tests" / "PaginaHistorial.test.tsx",
    _REPO_ROOT / "backend" / "app" / "presentation" / "spanish_dictionary.py",
    _REPO_ROOT / "backend" / "app" / "presentation" / "reason_texts.py",
    _REPO_ROOT / "backend" / "app" / "main.py",
    *sorted((_REPO_ROOT / "frontend" / "src" / "components").glob("*.ts")),
    *sorted((_REPO_ROOT / "frontend" / "src" / "components").glob("*.tsx")),
]

# Sección 47: lista literal de términos a detectar.
_TERMINOS_PROHIBIDOS = [
    "Loading",
    "Buy",
    "Sell",
    "Trade",
    "Up",
    "Down",
    "Yes",
    "No data",
    "Retry",
    "Settings",
    "Dashboard",
    "History",
    "Market closed",
]

# Excepciones documentadas (sección 47: "Permite excepciones documentadas").
# Cada entrada es una ocurrencia real detectada, revisada a mano y aceptada
# porque no es texto mostrado a un usuario.
_EXCEPCIONES: dict[str, set[str]] = {
    # Las propias pruebas enumeran los términos prohibidos para comprobar su
    # AUSENCIA del DOM renderizado (`queryByText`) — el string literal existe
    # en el archivo de prueba, pero nunca se muestra a un usuario.
    "frontend/src/tests/PaginaHistorial.test.tsx": {"Loading", "Yes"},
    "frontend/src/tests/PaginaPrincipal.test.tsx": {
        "Loading",
        "Buy",
        "Sell",
        "Retry",
        "Settings",
        "Up",
    },
}

# Coincide con un término solo como palabra completa y nunca como segmento de
# una ruta HTTP (`/decisions/history`) o de un identificador con guiones.
_PATRON = re.compile(
    r"(?<![/\w-])(" + "|".join(re.escape(t) for t in _TERMINOS_PROHIBIDOS) + r")(?![\w-])",
    re.IGNORECASE,
)

# Solo el texto que un usuario podría llegar a ver: contenido de literales de
# cadena (Python/TypeScript) y de nodos de texto JSX. Deliberadamente NO se
# escanea la línea completa: identificadores de código como `settings` o
# `retry` (una clave de opciones de TanStack Query) contendrían coincidencias
# falsas si se buscara sobre el código fuente en bruto.
_CADENA_RE = re.compile(
    r'"(?:[^"\\]|\\.)*"' r"|'(?:[^'\\]|\\.)*'" r"|`(?:[^`\\]|\\.)*`",
)
_INTERPOLACION_RE = re.compile(r"\$\{[^}]*\}")
_TEXTO_JSX_RE = re.compile(r">([^<>{}]+)<")


def _texto_visible_en(linea: str) -> str:
    fragmentos = []
    for coincidencia in _CADENA_RE.finditer(linea):
        contenido = coincidencia.group(0)[1:-1]
        contenido = _INTERPOLACION_RE.sub(" ", contenido)
        fragmentos.append(contenido)
    for coincidencia in _TEXTO_JSX_RE.finditer(linea):
        fragmentos.append(coincidencia.group(1))
    return " ".join(fragmentos)


def _buscar_violaciones(path: Path) -> list[tuple[int, str]]:
    texto = path.read_text(encoding="utf-8")
    excepciones_originales = _EXCEPCIONES.get(
        str(path.relative_to(_REPO_ROOT)).replace("\\", "/"), set()
    )
    excepciones = {t.lower() for t in excepciones_originales}
    violaciones = []
    for numero, linea in enumerate(texto.splitlines(), start=1):
        texto_visible = _texto_visible_en(linea)
        for coincidencia in _PATRON.finditer(texto_visible):
            termino = coincidencia.group(1)
            if termino.lower() in excepciones:
                continue
            violaciones.append((numero, linea.strip()))
    return violaciones


def main() -> int:
    total_violaciones = 0
    for path in _ARCHIVOS_A_REVISAR:
        if not path.exists():
            print(f"ADVERTENCIA: no se encontró {path.relative_to(_REPO_ROOT)}", file=sys.stderr)
            continue
        violaciones = _buscar_violaciones(path)
        for numero, linea in violaciones:
            total_violaciones += 1
            print(f"{path.relative_to(_REPO_ROOT)}:{numero}: {linea}")

    if total_violaciones:
        print(f"\n{total_violaciones} término(s) en inglés sin excepción documentada.")
        return 1

    print("Interfaz en español: sin violaciones (sección 47).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
