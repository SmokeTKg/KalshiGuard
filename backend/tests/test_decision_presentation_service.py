"""Pruebas de contrato de `DecisionPresentationService` (sección 32): el objeto
producido debe tener exactamente esta forma, estar en español, y nunca
exponer nombres de variables, hiperparámetros, hashes ni otros detalles
internos."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.domain.enums import (
    DataQualityLevel,
    FavoredSide,
    MarketStatus,
    OperationalOutcome,
    PriceDirection,
    RiskLevel,
)
from app.presentation.decision_presentation_service import PresentationInput, build_presentation
from app.services.decision_engine import Decision

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def _decision(**overrides: object) -> Decision:
    defaults: dict[str, object] = dict(
        outcome=OperationalOutcome.UP,
        quality=DataQualityLevel.GOOD,
        risk=RiskLevel.LOW,
        reasons=("SUFFICIENT_EDGE_YES",),
        direction=PriceDirection.UP,
        favored_side=FavoredSide.YES,
        probability_estimated=Decimal("0.64"),
        probability_market=Decimal("0.55"),
        interval_lower=Decimal("0.59"),
        interval_upper=Decimal("0.68"),
        edge_points=Decimal("7.3"),
        model_version="v1",
    )
    defaults.update(overrides)
    return Decision(**defaults)  # type: ignore[arg-type]


def _input(**overrides: object) -> PresentationInput:
    defaults: dict[str, object] = dict(
        market_id="KXBTC-26JUL2317-T100000",
        question="¿Bitcoin estará por encima de $100,000?",
        market_status=MarketStatus.OPEN,
        close_time=T0 + timedelta(hours=1),
        time_remaining_seconds=3600,
        decision=_decision(),
        updated_at=T0,
    )
    defaults.update(overrides)
    return PresentationInput(**defaults)  # type: ignore[arg-type]


def test_contract_shape_matches_section_32() -> None:
    result = build_presentation(_input())
    assert set(result.keys()) == {
        "mercado",
        "resultado",
        "probabilidad",
        "ventaja",
        "motor_origen",
        "aprendizaje_estado",
        "riesgo",
        "calidad_datos",
        "razones",
        "actualizado_en",
        "aviso",
    }
    assert set(result["mercado"].keys()) == {
        "id",
        "pregunta",
        "estado",
        "cierre",
        "tiempo_restante_segundos",
    }
    assert set(result["resultado"].keys()) == {"codigo", "titulo", "lado_favorecido", "resumen"}


def test_decision_origin_is_reported_separately_from_the_outcome() -> None:
    """Sección 5: el origen (motor inicial o modelo campeón) es un campo
    propio, nunca sustituye la decisión real (SUBE/BAJA/NO OPERAR/...)."""

    motor_inicial = build_presentation(_input(decision_origin="MOTOR_INICIAL"))
    modelo_campeon = build_presentation(_input(decision_origin="MODELO_CAMPEON"))
    sin_dato = build_presentation(_input(decision_origin=None))

    assert motor_inicial["motor_origen"] == "Motor inicial"
    assert modelo_campeon["motor_origen"] == "Modelo campeón"
    assert sin_dato["motor_origen"] == "No disponible"
    # El resultado real nunca cambia según el origen.
    assert motor_inicial["resultado"]["codigo"] == modelo_campeon["resultado"]["codigo"] == "SUBE"


def test_learning_status_never_replaces_the_real_decision() -> None:
    """Ejemplo correcto de la sección 5: Decisión: NO OPERAR / Motor: Motor
    inicial / Aprendizaje: Validación en curso — nunca "Decisión: VALIDACIÓN
    EN CURSO" como única respuesta operativa."""

    result = build_presentation(
        _input(
            decision=_decision(outcome=OperationalOutcome.NO_TRADE, reasons=("INSUFFICIENT_EDGE",)),
            decision_origin="MOTOR_INICIAL",
            has_champion_model=False,
        )
    )

    assert result["resultado"]["codigo"] == "NO OPERAR"
    assert result["motor_origen"] == "Motor inicial"
    assert result["aprendizaje_estado"] == "Validación en curso"

    with_champion = build_presentation(
        _input(
            decision=_decision(outcome=OperationalOutcome.NO_TRADE, reasons=("INSUFFICIENT_EDGE",)),
            decision_origin="MOTOR_INICIAL",
            has_champion_model=True,
        )
    )
    assert with_champion["aprendizaje_estado"] == "Modelo campeón aprobado"
    assert set(result["probabilidad"].keys()) == {
        "estimada_porcentaje",
        "mercado_porcentaje",
        "intervalo_texto",
    }
    assert set(result["ventaja"].keys()) == {"puntos", "texto"}
    assert set(result["riesgo"].keys()) == {"nivel", "texto"}
    assert set(result["calidad_datos"].keys()) == {"nivel", "texto"}


def test_result_is_json_serializable() -> None:
    result = build_presentation(_input())
    json.dumps(result)  # no debe lanzar


def test_up_outcome_shows_spanish_codes_and_side() -> None:
    result = build_presentation(_input())
    assert result["resultado"]["codigo"] == "SUBE"
    assert result["resultado"]["lado_favorecido"] == "SÍ"
    assert result["mercado"]["estado"] == "ABIERTO"
    assert result["probabilidad"]["estimada_porcentaje"] == 64
    assert result["probabilidad"]["mercado_porcentaje"] == 55
    assert result["probabilidad"]["intervalo_texto"] == "Entre 59 % y 68 %"
    assert result["ventaja"]["puntos"] == 7.3
    assert "7.3" in result["ventaja"]["texto"]
    assert result["aviso"] == (
        "Esta herramienta ofrece análisis probabilístico. "
        "No garantiza resultados y no ejecuta operaciones."
    )


def test_validating_outcome_has_no_probability_or_edge() -> None:
    decision = _decision(
        outcome=OperationalOutcome.VALIDATING,
        reasons=("NO_CHAMPION_MODEL",),
        direction=None,
        favored_side=None,
        probability_estimated=None,
        probability_market=Decimal("0.55"),
        interval_lower=None,
        interval_upper=None,
        edge_points=None,
    )
    result = build_presentation(_input(decision=decision))
    assert result["resultado"]["codigo"] == "VALIDACIÓN EN CURSO"
    assert result["ventaja"] is None
    assert result["probabilidad"]["estimada_porcentaje"] is None
    assert result["probabilidad"]["mercado_porcentaje"] == 55


def test_incompatible_market_uses_the_specific_reason_when_available() -> None:
    decision = _decision(
        outcome=OperationalOutcome.INCOMPATIBLE_MARKET,
        reasons=("INCOMPATIBLE_MARKET",),
        direction=None,
        favored_side=None,
        probability_estimated=None,
        probability_market=None,
        interval_lower=None,
        interval_upper=None,
        edge_points=None,
    )
    result = build_presentation(
        _input(decision=decision, incompatibility_reason="El activo no es Bitcoin.")
    )
    assert result["resultado"]["resumen"] == "El activo no es Bitcoin."
    assert result["probabilidad"] is None
    assert result["ventaja"] is None


def test_reasons_are_capped_at_three_and_in_spanish() -> None:
    decision = _decision(
        reasons=(
            "SUFFICIENT_EDGE_YES",
            "ELEVATED_VOLATILITY_REGIME",
            "ACCEPTABLE_QUALITY",
            "HIGH_RISK",
        )
    )
    result = build_presentation(_input(decision=decision))
    assert len(result["razones"]) <= 3
    for reason in result["razones"]:
        assert isinstance(reason, str)
        assert reason != ""


def test_no_internal_details_leak_into_the_contract() -> None:
    result = build_presentation(_input())
    serialized = json.dumps(result)
    forbidden_substrings = [
        "model_version",
        "feature_vector",
        "hash",
        "Decimal",
        "hyperparameter",
        "content_hash",
    ]
    for substring in forbidden_substrings:
        assert substring not in serialized


def test_no_raw_english_status_codes_leak() -> None:
    result = build_presentation(_input())
    serialized = json.dumps(result, ensure_ascii=False)
    for raw_code in ("UP", "NO_TRADE", "VALIDATING", "OPEN", "GOOD"):
        assert raw_code not in serialized
