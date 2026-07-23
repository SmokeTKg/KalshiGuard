"""CLI de reversión de modelo (fase 9, sección 24: "mantén reversión
inmediata al modelo anterior").

Revierte el campeón vigente a una versión anterior ya registrada, sin
reentrenar nada. Es una operación deliberadamente manual — quien opera el
sistema decide cuándo revertir (por ejemplo, tras ver una señal de deriva de
calibración en `GET /system/status` o en `scripts/train_model.py`), nunca se
dispara sola.

Uso:
    cd backend
    ./.venv/Scripts/python -m scripts.rollback_model --list
    ./.venv/Scripts/python -m scripts.rollback_model --to <version>
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime

from app.models.base import get_session_factory
from app.repositories.model_registry_repository import ModelRegistryRepository


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="Muestra el historial de modelos.")
    parser.add_argument("--to", metavar="VERSION", help="Versión a la que revertir.")
    return parser.parse_args()


async def main() -> None:
    args = _parse_args()
    if not args.list and not args.to:
        print("Especifica --list para ver el historial, o --to VERSION para revertir.")
        return

    session_factory = get_session_factory()
    async with session_factory() as session:
        registry = ModelRegistryRepository(session)

        if args.list:
            history = await registry.list_history()
            if not history:
                print("El registro de modelos está vacío.")
                return
            for model in history:
                marker = " (campeón actual)" if model.status.value == "CHAMPION" else ""
                print(
                    f"{model.version} — {model.algorithm} — {model.status.value}{marker} "
                    f"— entrenado {model.trained_at.isoformat()}"
                )
            return

        rolled_back = await registry.rollback_to(args.to, rolled_back_at=datetime.now(UTC))
        await session.commit()
        print(f"Campeón revertido a: {rolled_back.version} ({rolled_back.algorithm})")


if __name__ == "__main__":
    asyncio.run(main())
