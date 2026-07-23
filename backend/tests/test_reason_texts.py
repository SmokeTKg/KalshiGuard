from __future__ import annotations

from app.presentation.reason_texts import REASON_TEXT, translate_reasons


def test_translate_reasons_caps_at_three() -> None:
    codes = ("SUFFICIENT_EDGE_YES", "MODEL_MARKET_DISAGREEMENT", "ACCEPTABLE_QUALITY", "HIGH_RISK")
    result = translate_reasons(codes)
    assert len(result) == 3


def test_translate_reasons_deduplicates() -> None:
    result = translate_reasons(("LOW_DEPTH", "UNRELIABLE_MARKET_PRICE"))
    # Ambos códigos comparten el mismo texto en español ("poca liquidez").
    assert len(result) == 1


def test_translate_reasons_skips_unknown_codes() -> None:
    result = translate_reasons(("NOT_A_REAL_CODE", "HIGH_RISK"))
    assert result == [REASON_TEXT["HIGH_RISK"]]


def test_translate_reasons_empty_for_no_codes() -> None:
    assert translate_reasons(()) == []


def test_translate_reasons_covers_drift_codes() -> None:
    result = translate_reasons(("DRIFT_DETECTED",))
    assert result == [REASON_TEXT["DRIFT_DETECTED"]]


def test_every_reason_text_is_a_non_empty_spanish_sentence() -> None:
    for code, text in REASON_TEXT.items():
        assert isinstance(text, str)
        assert len(text) > 0, f"código sin texto: {code}"
