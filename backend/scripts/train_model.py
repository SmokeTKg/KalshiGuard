"""CLI de entrenamiento (fase 8, secciones 22 y 24).

Construye un conjunto de datos histórico real (mercados de Kalshi ya
liquidados + velas de Binance/Kalshi), entrena y evalúa candidatos mediante
validación walk-forward, decide si alguno puede convertirse en campeón, y
registra todo en la base de datos operativa (`training_runs`,
`trained_models`) — nunca en un proceso en segundo plano automático: el
reentrenamiento controlado (cuándo volver a ejecutar esto) es una decisión
deliberada de la fase 9, no algo que este script decida por sí solo.

Uso:
    cd backend && ./.venv/Scripts/python -m scripts.train_model
    ./.venv/Scripts/python -m scripts.train_model --lookback-hours 336 --limit-markets 6000
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
from datetime import UTC, datetime
from pathlib import Path

import joblib

from app.clients.binance_client import BinanceClient
from app.clients.kalshi_client import KalshiClient
from app.config import get_settings
from app.domain.enums import DriftSeverity
from app.ml.dataset import DatasetBuilder, TrainingExample
from app.ml.training_service import (
    AlgorithmName,
    TrainingResult,
    decide_promotion,
    train_and_evaluate,
)
from app.models.base import get_session_factory
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.repositories.training_run_repository import TrainingRunRepository
from app.services.drift_detection_service import DriftDetectionService

ALGORITHMS: tuple[AlgorithmName, ...] = (
    "logistic_regression_calibrated",
    "hist_gradient_boosting",
)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series-ticker", default="KXBTC")
    parser.add_argument("--lookback-hours", type=int, default=168)
    parser.add_argument("--limit-markets", type=int, default=4000)
    parser.add_argument("--decision-offset-seconds", type=int, default=900)
    parser.add_argument("--probability-band-low", type=float, default=0.03)
    parser.add_argument("--probability-band-high", type=float, default=0.97)
    parser.add_argument("--train-size", type=int, default=120)
    parser.add_argument("--calibration-size", type=int, default=40)
    parser.add_argument("--evaluation-size", type=int, default=40)
    parser.add_argument("--concurrency", type=int, default=3)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Entrena y evalúa pero no registra nada en la base de datos.",
    )
    return parser.parse_args()


def _print_progress(completed: int, total: int) -> None:
    if completed % 50 == 0 or completed == total:
        print(f"  progreso: {completed}/{total} mercados procesados", flush=True)


async def _build_dataset(args: argparse.Namespace) -> list[TrainingExample]:
    async with KalshiClient() as kalshi_client, BinanceClient() as binance_client:
        builder = DatasetBuilder(kalshi_client, binance_client)
        examples = await builder.build(
            series_ticker=args.series_ticker,
            lookback_hours=args.lookback_hours,
            decision_offset_seconds=args.decision_offset_seconds,
            limit_markets=args.limit_markets,
            concurrency=args.concurrency,
            probability_band=(args.probability_band_low, args.probability_band_high),
            on_progress=_print_progress,
        )
        if builder.last_build_failures:
            print(
                f"Advertencia: {len(builder.last_build_failures)} mercados fallaron y se omitieron."
            )
        return examples


def _artifact_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def _run_one_algorithm(
    algorithm: AlgorithmName,
    examples: list[TrainingExample],
    args: argparse.Namespace,
    current_champion_mean_brier: float | None,
    drift_severity: DriftSeverity,
) -> tuple[TrainingResult | None, str]:
    result = train_and_evaluate(
        examples,
        algorithm=algorithm,
        train_size=args.train_size,
        calibration_size=args.calibration_size,
        evaluation_size=args.evaluation_size,
    )
    if result is None:
        return None, "No hay suficientes ejemplos para un solo pliegue walk-forward completo."

    decision = decide_promotion(
        result,
        current_champion_mean_brier=current_champion_mean_brier,
        drift_severity=drift_severity,
    )
    return result, decision.reason if not decision.approved else decision.reason


async def main() -> None:
    args = _parse_args()
    settings = get_settings()
    started_at = datetime.now(UTC)

    print(f"Construyendo conjunto de datos ({args.series_ticker}, {args.lookback_hours}h)...")
    examples = await _build_dataset(args)
    print(f"Ejemplos construidos: {len(examples)}")
    if examples:
        yes_count = sum(1 for e in examples if e.label_yes)
        print(f"  SÍ: {yes_count} / NO: {len(examples) - yes_count}")

    session_factory = get_session_factory()
    model_directory = Path(settings.model_directory)
    model_directory.mkdir(parents=True, exist_ok=True)

    async with session_factory() as session:
        registry = ModelRegistryRepository(session)
        run_repo = TrainingRunRepository(session)
        current_champion = await registry.get_champion()
        current_champion_brier = (
            (current_champion.metrics or {}).get("mean_brier_score")
            if current_champion is not None
            else None
        )

        drift = await DriftDetectionService(session, settings).assess(started_at)
        print(f"\nDeriva actual: {drift.overall_severity.value}")
        for signal in drift.signals:
            if signal.severity != DriftSeverity.NONE:
                print(f"  - {signal.name}: {signal.severity.value} — {signal.message}")
        if drift.overall_severity == DriftSeverity.SEVERE:
            print("  Hay una deriva importante: no se promoverá ningún modelo en esta ejecución.")

        best_candidate: tuple[AlgorithmName, TrainingResult] | None = None
        for algorithm in ALGORITHMS:
            print(f"\n=== Entrenando {algorithm} ===")
            training_run = await run_repo.start(
                started_at=started_at,
                dataset_version=f"{args.series_ticker}_{len(examples)}_{started_at:%Y%m%dT%H%M%S}",
                dataset_size=len(examples),
                time_window={
                    "lookback_hours": args.lookback_hours,
                    "decision_offset_seconds": args.decision_offset_seconds,
                },
                temporal_split={
                    "train_size": args.train_size,
                    "calibration_size": args.calibration_size,
                    "evaluation_size": args.evaluation_size,
                },
                algorithm=algorithm,
                config=vars(args),
            )

            result, reason = await _run_one_algorithm(
                algorithm, examples, args, current_champion_brier, drift.overall_severity
            )

            if result is None:
                print(f"  {reason}")
                await run_repo.finish(
                    training_run,
                    finished_at=datetime.now(UTC),
                    status="INSUFFICIENT_DATA",
                    errors=[reason],
                )
                continue

            print(f"  Brier promedio: {result.mean_brier_score}")
            print(
                f"  Estabilidad (desv. estándar entre pliegues): {result.stability_std_brier_score}"
            )
            print(f"  Pliegues evaluados: {len(result.fold_metrics)}")
            print(f"  Decisión: {reason}")

            metrics_summary = {
                "mean_brier_score": result.mean_brier_score,
                "stability_std_brier_score": result.stability_std_brier_score,
                "mean_calibration_error": result.mean_calibration_error,
                "folds": len(result.fold_metrics),
            }
            await run_repo.finish(
                training_run,
                finished_at=datetime.now(UTC),
                status="COMPLETED",
                metrics=metrics_summary,
            )

            decision = decide_promotion(
                result,
                current_champion_mean_brier=current_champion_brier,
                drift_severity=drift.overall_severity,
            )
            if not decision.approved:
                continue

            if best_candidate is None or (
                result.mean_brier_score is not None
                and best_candidate[1].mean_brier_score is not None
                and result.mean_brier_score < best_candidate[1].mean_brier_score
            ):
                best_candidate = (algorithm, result)

        if args.dry_run:
            print("\n--dry-run: no se registra nada en el registro de modelos.")
            await session.rollback()
            return

        if best_candidate is None:
            print("\nNingún candidato superó los criterios de promoción (sección 24).")
            await session.commit()
            return

        algorithm, result = best_candidate
        trained_at = datetime.now(UTC)
        version = f"{algorithm}_{trained_at:%Y%m%dT%H%M%S}"
        artifact_path = model_directory / f"{version}.joblib"
        joblib.dump(result.final_model, artifact_path)

        candidate_model = await registry.register_candidate(
            version=version,
            algorithm=algorithm,
            training_run_id=None,
            feature_names=result.feature_names,
            metrics={
                "mean_brier_score": result.mean_brier_score,
                "stability_std_brier_score": result.stability_std_brier_score,
                "mean_calibration_error": result.mean_calibration_error,
            },
            artifact_path=str(artifact_path),
            artifact_hash=_artifact_hash(artifact_path),
            trained_at=trained_at,
        )
        promoted = await registry.promote_to_champion(
            candidate_model,
            reason=decide_promotion(
                result,
                current_champion_mean_brier=current_champion_brier,
                drift_severity=drift.overall_severity,
            ).reason,
            promoted_at=trained_at,
        )
        await session.commit()
        print(f"\nNuevo campeón promovido: {promoted.version} ({promoted.algorithm})")


if __name__ == "__main__":
    asyncio.run(main())
