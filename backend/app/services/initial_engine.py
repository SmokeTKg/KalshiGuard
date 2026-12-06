"""Motor operativo inicial: un modelo determinista, transparente y
reproducible que NO depende de historial resuelto ni de un modelo de
aprendizaje automático entrenado (arquitectura de dos niveles pedida
explícitamente: "1. Motor operativo inicial" / "2. Sistema de aprendizaje y
mejora"). Implementa `ChampionModelPort` para conectarse sin cambios al
resto del pipeline de decisión ya existente
(`ProbabilityService` → `DecisionEngine`) — la ausencia de un modelo campeón
deja de significar "no hay predicción posible".

PUNTUACIÓN (documentada y reproducible):

1. ANCLA ESTADÍSTICA — `probability_yes = base_exceedance_probability`
   (ya calculado en `app/features/cross_features.py`): la probabilidad de que
   el precio de Bitcoin supere el umbral del mercado al cierre, bajo un
   paseo aleatorio log-normal SIN DERIVA, calibrado con la volatilidad
   realmente observada (sección 19 de la especificación original). No asume que
   Bitcoin tienda a subir o bajar — sin ninguna otra evidencia, converge a
   0.5 según qué tan lejos esté el precio del umbral respecto a la
   volatilidad y el tiempo restante. Esto es lo que evita cualquier sesgo
   estructural hacia SUBE o hacia BAJA (sección 3 del requerimiento).

   Si esta ancla no se puede calcular (falta el precio, el umbral, la
   volatilidad, el tiempo restante, o el comparador no es de umbral simple),
   `predict` devuelve `None` — el llamador (`DecisionEngine`) ya sabe tratar
   la ausencia de probabilidad como una interpretación imposible del ciclo
   actual, no como una excusa para inventar una.

2. INCERTIDUMBRE — comienza en `BASE_UNCERTAINTY` (más alta que la de un
   modelo calibrado por aprendizaje automático, porque este motor nunca fue
   validado contra resultados reales) y crece con evidencia de riesgo o de
   variables ausentes, cada una acotada y normalizada contra un umbral que
   YA usa el resto del sistema (para no inventar constantes nuevas sin
   relación con el resto del pipeline):

   - Variables corroborantes ausentes (momentum, volatilidad de corto
     plazo, libro de Binance, consistencia de Kalshi): penalización
     proporcional a la fracción ausente, igual que hace
     `ChampionRegistryModel` con sus propias variables de entrenamiento.
     Un libro de Binance no disponible en este ciclo (una fuente separada
     de la ingesta) es normal, no un fallo — el peso es deliberadamente
     moderado para no bloquear el motor solo por eso.
   - Régimen de volatilidad inestable (`btc_volatility_regime` lejos de 1):
     el corto plazo se está moviendo de forma muy distinta al último tramo
     largo — el paseo aleatorio calibrado con volatilidad de 1 hora es menos
     confiable en ese momento.
   - Diferencial de Kalshi por ENCIMA de `settings.max_market_spread` (el
     mismo umbral que ya usa `MarketProbabilityService`/`DataQualityService`
     para decidir qué es un diferencial "amplio") — un diferencial igual o
     menor que la referencia no penaliza nada, solo el exceso sobre ella.
   - Profundidad de Kalshi por DEBAJO de `settings.min_market_depth` (el
     mismo umbral que ya usa `DataQualityService`) — solo el déficit
     respecto a la referencia, nunca la profundidad absoluta.

   Deliberadamente NO se incluye aquí el desacuerdo entre el ancla
   estadística y el precio de mercado de Kalshi
   (`model_market_disagreement`): ese desacuerdo es exactamente la ventaja
   que `compute_edge` ya exige para producir SUBE/BAJA, y `RiskAssessmentService`
   ya lo trata como riesgo MEDIO cuando es grande (sección 28) — penalizarlo
   otra vez aquí como incertidumbre restaría del margen de ventaja la misma
   señal que la sostiene, haciendo casi imposible operar incluso con
   evidencia fuerte y coherente.

   La incertidumbre resultante alimenta el mismo `max_allowed_uncertainty`
   que ya usa `DecisionEngine` para exigir NO OPERAR ante evidencia débil, y
   el mismo cálculo de ventaja (`compute_edge`) que ya exige que la
   probabilidad estimada se aleje lo suficiente del precio de mercado de
   Kalshi antes de producir SUBE o BAJA — ninguna lógica nueva de "no
   operar" se duplica aquí, solo se alimentan con honestidad las que ya
   existían.

ROLLBACK AUTOMÁTICO (sección 9): `CascadingModel` intenta el modelo campeón
primero; si no existe, no carga, o no puede predecir para este ciclo
(artefacto corrupto, variables incompatibles, excepción de inferencia), cae
automáticamente a este motor inicial en la misma llamada — el sistema nunca
se queda sin ninguna predicción disponible mientras el ancla estadística
pueda calcularse.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.config import Settings
from app.services.probability_service import ChampionModelPort, ModelPrediction

__all__ = [
    "MOTOR_INICIAL_VERSION",
    "is_motor_inicial",
    "InitialEngineModel",
    "CascadingModel",
]

MOTOR_INICIAL_VERSION = "MOTOR_INICIAL_v1"
CALIBRATION_STATUS_SIN_ML = "SIN_CALIBRACION_ML"

BASE_UNCERTAINTY = Decimal("0.06")
MAX_UNCERTAINTY = Decimal("0.5")
MIN_PROBABILITY = Decimal("0.001")
MAX_PROBABILITY = Decimal("0.999")

_MISSING_FEATURE_WEIGHT = Decimal("0.12")
_VOLATILITY_REGIME_WEIGHT = Decimal("0.10")
_KALSHI_SPREAD_WEIGHT = Decimal("0.10")
_KALSHI_DEPTH_WEIGHT = Decimal("0.10")

# Variables corroborantes: ninguna es indispensable por sí sola (el ancla
# estadística ya es una probabilidad completa sin ellas), pero su ausencia
# conjunta señala que hay menos evidencia de mercado real respaldando la
# lectura estadística — igual que la penalización por variables ausentes de
# `ChampionRegistryModel`, aplicada aquí a un conjunto fijo y documentado en
# vez de a la lista de variables de un modelo entrenado.
_CORROBORATING_FEATURES: tuple[str, ...] = (
    "btc_recent_slope_5m",
    "btc_volatility_5m",
    "binance_spread_bps",
    "binance_imbalance",
    "kalshi_consistency_gap",
)


def is_motor_inicial(model_version: str | None) -> bool:
    """`True` cuando una decisión (o su `model_version` persistido) proviene
    del motor inicial determinista, no de un modelo campeón entrenado."""

    return model_version is not None and model_version.startswith(MOTOR_INICIAL_VERSION)


def _to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _bounded_penalty(ratio: Decimal, weight: Decimal) -> Decimal:
    """Penalización proporcional a `ratio`, nunca negativa ni mayor que `weight`."""

    if ratio <= 0:
        return Decimal(0)
    return min(weight, ratio * weight)


@dataclass(frozen=True)
class InitialEngineModel:
    """`ChampionModelPort` real que nunca depende de un modelo entrenado.
    Ver el docstring del módulo para la puntuación completa."""

    settings: Settings

    def predict(self, feature_values: dict[str, Any]) -> ModelPrediction | None:
        p_yes = _to_decimal(feature_values.get("base_exceedance_probability"))
        if p_yes is None:
            return None
        p_yes = min(MAX_PROBABILITY, max(MIN_PROBABILITY, p_yes))

        uncertainty = BASE_UNCERTAINTY

        missing = sum(1 for key in _CORROBORATING_FEATURES if feature_values.get(key) is None)
        missing_fraction = Decimal(missing) / Decimal(len(_CORROBORATING_FEATURES))
        uncertainty += missing_fraction * _MISSING_FEATURE_WEIGHT

        regime = _to_decimal(feature_values.get("btc_volatility_regime"))
        if regime is not None:
            uncertainty += _bounded_penalty(abs(regime - 1), _VOLATILITY_REGIME_WEIGHT)

        kalshi_spread = _to_decimal(feature_values.get("kalshi_spread"))
        reference_spread = Decimal(str(self.settings.max_market_spread))
        if kalshi_spread is not None and reference_spread > 0 and kalshi_spread > reference_spread:
            excess = (kalshi_spread - reference_spread) / reference_spread
            uncertainty += _bounded_penalty(excess, _KALSHI_SPREAD_WEIGHT)

        kalshi_depth = _to_decimal(feature_values.get("kalshi_depth"))
        reference_depth = Decimal(str(self.settings.min_market_depth))
        if kalshi_depth is not None and reference_depth > 0 and kalshi_depth < reference_depth:
            shortfall = (reference_depth - kalshi_depth) / reference_depth
            uncertainty += _bounded_penalty(shortfall, _KALSHI_DEPTH_WEIGHT)

        uncertainty = min(MAX_UNCERTAINTY, uncertainty)

        return ModelPrediction(
            probability_yes=p_yes,
            uncertainty=uncertainty,
            model_version=MOTOR_INICIAL_VERSION,
            calibration_status=CALIBRATION_STATUS_SIN_ML,
        )


@dataclass(frozen=True)
class CascadingModel:
    """Intenta el modelo campeón primero; si no existe o no puede predecir
    para este ciclo, cae automáticamente al motor inicial (sección 9:
    "rollback al motor inicial" ante error, deriva grave, o datos
    incompatibles del campeón) — nunca dentro de la misma llamada deja al
    sistema sin ninguna predicción disponible."""

    champion: ChampionModelPort | None
    initial_engine: InitialEngineModel

    def predict(self, feature_values: dict[str, Any]) -> ModelPrediction | None:
        if self.champion is not None:
            result = self.champion.predict(feature_values)
            if result is not None:
                return result
        return self.initial_engine.predict(feature_values)
