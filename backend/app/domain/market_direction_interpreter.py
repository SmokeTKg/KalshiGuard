"""`MarketDirectionInterpreter` (sección 7 del megaprompt).

Convierte los metadatos crudos de un mercado (`RawMarketInput`) en una
representación semántica normalizada (`NormalizedMarket`). Nunca decide una
dirección a partir de palabras sueltas del título: exige un patrón textual
completo (verbo + umbral numérico) o, preferentemente, un umbral ya
estructurado provisto por el proveedor. Cuando las reglas son ambiguas o el
activo no es Bitcoin, marca el mercado como `MERCADO_NO_COMPATIBLE` con un
motivo explícito en vez de adivinar.

Ver también `docs/INTERPRETACION_DE_MERCADOS.md` para las limitaciones
conocidas de este parser basado en heurísticas deterministas (no es un modelo
de lenguaje: no "entiende" las reglas, solo reconoce patrones conocidos).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation

from app.domain.direction_translation import translate_direction_to_side
from app.domain.entities import NormalizedMarket, RawMarketInput
from app.domain.enums import Comparator, EventType, FavoredSide, MarketCompatibility, PriceDirection

MIN_CONFIDENCE_FOR_COMPATIBILITY = 0.6

_BITCOIN_TOKENS = ("bitcoin", "btc", "btcusdt", "xbt")

_NUM = r"\$?([\d][\d,]*(?:\.\d+)?)"

_RANGE_PATTERN = re.compile(rf"\bbetween\s+{_NUM}\s+and\s+{_NUM}\b", re.IGNORECASE)
_FAIL_TO_TOUCH_PATTERN = re.compile(
    rf"\b(?:never|fails?\s+to|does\s+not|will\s+not|won'?t)\b[^.]{{0,30}}?"
    rf"\b(?:reach(?:es)?|touch(?:es)?|hits?)\b[^.]{{0,20}}?{_NUM}",
    re.IGNORECASE,
)
_STAY_BELOW_PATTERN = re.compile(rf"\bstays?\s+below\b[^.]{{0,20}}?{_NUM}", re.IGNORECASE)
_TOUCH_PATTERN = re.compile(
    rf"\b(?:reach(?:es)?|touches?|hits?)\b[^.]{{0,20}}?{_NUM}", re.IGNORECASE
)
_PCT_UP_PATTERN = re.compile(
    r"\b(?:rise|increase|gain|climb)s?\b[^.]{0,20}?(?:by\s+)?([\d]+(?:\.\d+)?)\s*%", re.IGNORECASE
)
_PCT_DOWN_PATTERN = re.compile(
    r"\b(?:fall|decrease|drop|lose|declin\w*)s?\b[^.]{0,20}?(?:by\s+)?([\d]+(?:\.\d+)?)\s*%",
    re.IGNORECASE,
)
_ABOVE_PATTERN = re.compile(
    rf"\b(?:above|higher\s+than|greater\s+than|exceeds?|over)\b[^.]{{0,20}}?{_NUM}", re.IGNORECASE
)
_BELOW_PATTERN = re.compile(
    rf"\b(?:below|lower\s+than|less\s+than|under)\b[^.]{{0,20}}?{_NUM}", re.IGNORECASE
)
_DAILY_CLOSE_HINT_PATTERN = re.compile(
    r"\b(?:daily|intraday|today'?s|tomorrow'?s)\b[^.]{0,20}?\bclose\b", re.IGNORECASE
)

# Métricas de Bitcoin que no son el precio: si el mercado pregunta sobre esto en vez
# de sobre el precio, no es una pregunta de dirección de precio aunque mencione
# "above"/"below" un número (sección 7: "mercado que no es direccional").
_NON_DIRECTIONAL_HINTS = (
    "trading volume",
    "hash rate",
    "hashrate",
    "open interest",
    "number of transactions",
    "block reward",
    "network difficulty",
    "mining difficulty",
)


@dataclass(frozen=True)
class _ParsedRule:
    event_type: EventType
    comparator: Comparator | None
    threshold: Decimal | None
    threshold_high: Decimal | None
    confidence: float
    reason: str | None


def _to_decimal(raw_number: str) -> Decimal | None:
    try:
        return Decimal(raw_number.replace(",", ""))
    except (InvalidOperation, AttributeError):
        return None


class MarketDirectionInterpreter:
    """Traduce las reglas de un mercado a una representación normalizada."""

    def interpret(self, raw: RawMarketInput) -> NormalizedMarket:
        asset = self._resolve_asset(raw)
        if asset is None:
            return self._incompatible(
                raw,
                reason=(
                    "El activo de este mercado no se identificó como Bitcoin; "
                    "KalshiGuard solo analiza mercados de Bitcoin."
                ),
            )

        if raw.structured_comparator is not None and raw.structured_threshold is not None:
            parsed = self._from_structured_data(raw)
        else:
            combined_text = " ".join(
                part for part in (raw.title, raw.subtitle, raw.rules_text) if part
            )
            parsed = self._parse_text(combined_text)

        if parsed.event_type in (EventType.NON_DIRECTIONAL, EventType.UNKNOWN_FORMAT):
            return self._incompatible(
                raw,
                reason=parsed.reason
                or "No se reconoció un patrón de dirección de precio en las reglas del mercado.",
                asset=asset,
            )

        if parsed.confidence < MIN_CONFIDENCE_FOR_COMPATIBILITY:
            return self._incompatible(
                raw,
                reason=parsed.reason
                or "La confianza de interpretación es demasiado baja para operar este mercado.",
                asset=asset,
                confidence=parsed.confidence,
            )

        horizon_seconds = None
        if raw.open_time is not None and raw.close_time is not None:
            horizon_seconds = max(0, int((raw.close_time - raw.open_time).total_seconds()))

        market = NormalizedMarket(
            asset=asset,
            event_type=parsed.event_type,
            comparator=parsed.comparator,
            threshold=parsed.threshold,
            threshold_high=parsed.threshold_high,
            window_start=raw.open_time,
            window_end=raw.close_time,
            resolution_source=raw.resolution_source,
            favorable_direction_yes=None,
            favorable_direction_no=None,
            horizon_seconds=horizon_seconds,
            compatibility=MarketCompatibility.COMPATIBLE,
            incompatibility_reason=None,
            interpretation_confidence=parsed.confidence,
        )
        return self._with_favorable_directions(market)

    @staticmethod
    def _with_favorable_directions(market: NormalizedMarket) -> NormalizedMarket:
        up_translation = translate_direction_to_side(PriceDirection.UP, market)
        if up_translation.favored_side is None:
            favorable_yes, favorable_no = None, None
        elif up_translation.favored_side == FavoredSide.YES:
            favorable_yes, favorable_no = PriceDirection.UP, PriceDirection.DOWN
        else:
            favorable_yes, favorable_no = PriceDirection.DOWN, PriceDirection.UP

        return replace(
            market,
            favorable_direction_yes=favorable_yes,
            favorable_direction_no=favorable_no,
        )

    @staticmethod
    def _resolve_asset(raw: RawMarketInput) -> str | None:
        candidates = f"{raw.asset} {raw.symbol} {raw.title} {raw.subtitle}".lower()
        if any(token in candidates for token in _BITCOIN_TOKENS):
            return "BTC"
        return None

    @staticmethod
    def _from_structured_data(raw: RawMarketInput) -> _ParsedRule:
        assert raw.structured_comparator is not None
        assert raw.structured_threshold is not None
        event_type = (
            EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
            if raw.structured_comparator == Comparator.GREATER_THAN
            else (
                EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE
                if raw.structured_comparator == Comparator.LESS_THAN
                else EventType.PRICE_WITHIN_RANGE
            )
        )
        return _ParsedRule(
            event_type=event_type,
            comparator=raw.structured_comparator,
            threshold=raw.structured_threshold,
            threshold_high=raw.structured_threshold_high,
            confidence=1.0,
            reason=None,
        )

    @staticmethod
    def _parse_text(text: str) -> _ParsedRule:
        lowered = text.lower()
        if any(hint in lowered for hint in _NON_DIRECTIONAL_HINTS):
            return _ParsedRule(
                event_type=EventType.NON_DIRECTIONAL,
                comparator=None,
                threshold=None,
                threshold_high=None,
                confidence=0.0,
                reason=(
                    "Este mercado pregunta sobre una métrica de Bitcoin distinta del precio "
                    "(por ejemplo, volumen o tasa de hash), no sobre su dirección de precio."
                ),
            )

        range_match = _RANGE_PATTERN.search(text)
        if range_match:
            low = _to_decimal(range_match.group(1))
            high = _to_decimal(range_match.group(2))
            if low is not None and high is not None:
                if low > high:
                    low, high = high, low
                return _ParsedRule(
                    event_type=EventType.PRICE_WITHIN_RANGE,
                    comparator=Comparator.BETWEEN,
                    threshold=low,
                    threshold_high=high,
                    confidence=0.85,
                    reason=None,
                )

        fail_match = _FAIL_TO_TOUCH_PATTERN.search(text) or _STAY_BELOW_PATTERN.search(text)
        if fail_match:
            threshold = _to_decimal(fail_match.group(1))
            return _ParsedRule(
                event_type=EventType.FAIL_TO_TOUCH_LEVEL,
                comparator=None,
                threshold=threshold,
                threshold_high=None,
                confidence=0.75,
                reason=None,
            )

        touch_match = _TOUCH_PATTERN.search(text)
        if touch_match:
            threshold = _to_decimal(touch_match.group(1))
            return _ParsedRule(
                event_type=EventType.TOUCH_LEVEL_BEFORE_DATE,
                comparator=None,
                threshold=threshold,
                threshold_high=None,
                confidence=0.8,
                reason=None,
            )

        pct_up = _PCT_UP_PATTERN.search(text)
        pct_down = _PCT_DOWN_PATTERN.search(text)
        if pct_up and not pct_down:
            threshold = _to_decimal(pct_up.group(1))
            return _ParsedRule(
                event_type=EventType.PERCENTAGE_CHANGE,
                comparator=Comparator.GREATER_THAN,
                threshold=threshold,
                threshold_high=None,
                confidence=0.8,
                reason=None,
            )
        if pct_down and not pct_up:
            threshold = _to_decimal(pct_down.group(1))
            return _ParsedRule(
                event_type=EventType.PERCENTAGE_CHANGE,
                comparator=Comparator.LESS_THAN,
                threshold=threshold,
                threshold_high=None,
                confidence=0.8,
                reason=None,
            )
        if pct_up and pct_down:
            return _ParsedRule(
                event_type=EventType.UNKNOWN_FORMAT,
                comparator=None,
                threshold=None,
                threshold_high=None,
                confidence=0.0,
                reason=(
                    "Las reglas mencionan tanto un aumento como una disminución porcentual; "
                    "no se puede determinar una única condición direccional."
                ),
            )

        above_matches = list(_ABOVE_PATTERN.finditer(text))
        below_matches = list(_BELOW_PATTERN.finditer(text))
        above_values = {_to_decimal(m.group(1)) for m in above_matches} - {None}
        below_values = {_to_decimal(m.group(1)) for m in below_matches} - {None}

        if above_values and below_values and above_values != below_values:
            return _ParsedRule(
                event_type=EventType.UNKNOWN_FORMAT,
                comparator=None,
                threshold=None,
                threshold_high=None,
                confidence=0.0,
                reason=(
                    "Las reglas contienen señales contradictorias (menciona un umbral superior "
                    "y uno inferior distintos) y no pueden interpretarse con confianza."
                ),
            )

        is_close_flavored = bool(_DAILY_CLOSE_HINT_PATTERN.search(text))

        if above_values:
            threshold = next(iter(above_values))
            event_type = (
                EventType.DAILY_OR_INTRADAY_CLOSE
                if is_close_flavored
                else EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
            )
            return _ParsedRule(
                event_type=event_type,
                comparator=Comparator.GREATER_THAN,
                threshold=threshold,
                threshold_high=None,
                confidence=0.85,
                reason=None,
            )

        if below_values:
            threshold = next(iter(below_values))
            event_type = (
                EventType.DAILY_OR_INTRADAY_CLOSE
                if is_close_flavored
                else EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE
            )
            return _ParsedRule(
                event_type=event_type,
                comparator=Comparator.LESS_THAN,
                threshold=threshold,
                threshold_high=None,
                confidence=0.85,
                reason=None,
            )

        return _ParsedRule(
            event_type=EventType.UNKNOWN_FORMAT,
            comparator=None,
            threshold=None,
            threshold_high=None,
            confidence=0.0,
            reason="No se reconoció un patrón de dirección de precio en las reglas del mercado.",
        )

    @staticmethod
    def _incompatible(
        raw: RawMarketInput,
        reason: str,
        asset: str | None = None,
        confidence: float = 0.0,
    ) -> NormalizedMarket:
        return NormalizedMarket(
            asset=asset or (raw.asset or "UNKNOWN"),
            event_type=EventType.UNKNOWN_FORMAT,
            comparator=None,
            threshold=None,
            threshold_high=None,
            window_start=raw.open_time,
            window_end=raw.close_time,
            resolution_source=raw.resolution_source,
            favorable_direction_yes=None,
            favorable_direction_no=None,
            horizon_seconds=None,
            compatibility=MarketCompatibility.INCOMPATIBLE,
            incompatibility_reason=reason,
            interpretation_confidence=confidence,
        )
