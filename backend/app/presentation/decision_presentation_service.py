"""`DecisionPresentationService` (sección 32 de la especificación).

Único punto que produce el objeto que llega al frontend. La interfaz nunca
debe calcular probabilidades, ventaja, riesgo, ni acceder a variables o
hiperparámetros — todo eso ya se resolvió antes de llegar aquí. Esta función
solo traduce a español y aplica las reglas de redondeo prudente (sección 55).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.domain.enums import MarketStatus
from app.presentation.reason_texts import translate_reasons
from app.presentation.spanish_dictionary import (
    DISCLAIMER,
    decision_origin_text,
    learning_status_text,
    market_status_text,
    outcome_summary_text,
    outcome_text,
    outcome_title_text,
    quality_help_text,
    quality_text,
    risk_help_text,
    risk_text,
    side_text,
)
from app.services.decision_engine import Decision


@dataclass(frozen=True)
class PresentationInput:
    market_id: str
    question: str
    market_status: MarketStatus
    close_time: datetime | None
    time_remaining_seconds: int | None
    decision: Decision
    updated_at: datetime
    incompatibility_reason: str | None = None
    # Sección 5 (arquitectura de dos niveles): origen de ESTA decisión ya
    # persistida, y estado del aprendizaje del sistema en general en este
    # momento — dos conceptos distintos que nunca deben mezclarse. Ninguno
    # de los dos reemplaza `resultado.codigo`: la decisión real (SUBE/BAJA/
    # NO OPERAR/FALTAN DATOS/MERCADO NO COMPATIBLE) siempre se muestra, y
    # "validación en curso" solo puede aparecer aquí como estado secundario.
    decision_origin: str | None = None
    has_champion_model: bool = False


def _to_percentage(value: Decimal | None) -> int | None:
    if value is None:
        return None
    return int((value * 100).to_integral_value(rounding=ROUND_HALF_UP))


def build_presentation(data: PresentationInput) -> dict[str, Any]:
    decision = data.decision

    summary = (
        data.incompatibility_reason
        if data.incompatibility_reason and decision.outcome.value == "INCOMPATIBLE_MARKET"
        else outcome_summary_text(decision.outcome)
    )

    probabilidad = None
    if decision.probability_estimated is not None:
        estimada = _to_percentage(decision.probability_estimated)
        mercado = _to_percentage(decision.probability_market)
        lower = _to_percentage(decision.interval_lower)
        upper = _to_percentage(decision.interval_upper)
        intervalo_texto = (
            f"Entre {lower} % y {upper} %" if lower is not None and upper is not None else None
        )
        probabilidad = {
            "estimada_porcentaje": estimada,
            "mercado_porcentaje": mercado,
            "intervalo_texto": intervalo_texto,
        }
    elif decision.probability_market is not None:
        probabilidad = {
            "estimada_porcentaje": None,
            "mercado_porcentaje": _to_percentage(decision.probability_market),
            "intervalo_texto": None,
        }

    ventaja = None
    if decision.edge_points is not None:
        points = decision.edge_points.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        ventaja = {
            "puntos": float(points),
            "texto": f"Ventaja estimada: {points} puntos",
        }

    return {
        "mercado": {
            "id": data.market_id,
            "pregunta": data.question,
            "estado": market_status_text(data.market_status),
            "cierre": data.close_time.isoformat() if data.close_time else None,
            "tiempo_restante_segundos": data.time_remaining_seconds,
        },
        "resultado": {
            "codigo": outcome_text(decision.outcome),
            "titulo": outcome_title_text(decision.outcome),
            "lado_favorecido": side_text(decision.favored_side),
            "resumen": summary,
        },
        "probabilidad": probabilidad,
        "ventaja": ventaja,
        "riesgo": {
            "nivel": risk_text(decision.risk),
            "texto": risk_help_text(decision.risk),
        },
        "motor_origen": decision_origin_text(data.decision_origin),
        "aprendizaje_estado": learning_status_text(has_champion=data.has_champion_model),
        "calidad_datos": {
            "nivel": quality_text(decision.quality),
            "texto": quality_help_text(decision.quality),
        },
        "razones": translate_reasons(decision.reasons),
        "actualizado_en": data.updated_at.isoformat(),
        "aviso": DISCLAIMER,
    }
