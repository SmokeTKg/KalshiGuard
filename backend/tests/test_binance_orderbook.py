"""Pruebas de la reconstrucción del libro de órdenes de Binance (secciones 9.2 y
10 de la especificación): validación de secuencia, descarte de eventos antiguos,
detección de huecos y resincronización.
"""

from __future__ import annotations

from decimal import Decimal

from app.clients.binance_orderbook import DepthUpdateEvent, LocalOrderBook, OrderBookSyncState


def _event(
    first: int, final: int, bids: list[tuple[str, str]], asks: list[tuple[str, str]]
) -> DepthUpdateEvent:
    return DepthUpdateEvent(
        event_time_ms=0,
        symbol="BTCUSDT",
        first_update_id=first,
        final_update_id=final,
        bids=tuple((Decimal(p), Decimal(q)) for p, q in bids),
        asks=tuple((Decimal(p), Decimal(q)) for p, q in asks),
    )


class TestFlujoNormal:
    def test_snapshot_sin_eventos_previos_queda_sincronizado(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.load_snapshot(
            last_update_id=100,
            bids=[(Decimal("100.00"), Decimal("1.0"))],
            asks=[(Decimal("100.50"), Decimal("2.0"))],
        )
        assert book.state == OrderBookSyncState.SYNCHRONIZED
        assert book.best_bid == (Decimal("100.00"), Decimal("1.0"))
        assert book.best_ask == (Decimal("100.50"), Decimal("2.0"))

    def test_eventos_en_orden_se_aplican_correctamente(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.load_snapshot(100, [(Decimal("100.00"), Decimal("1.0"))], [])

        state = book.apply_event(_event(101, 101, [("100.00", "1.5")], []))
        assert state == OrderBookSyncState.SYNCHRONIZED
        assert book.bids[Decimal("100.00")] == Decimal("1.5")

        state = book.apply_event(_event(102, 102, [("100.00", "0")], []))
        assert state == OrderBookSyncState.SYNCHRONIZED
        assert Decimal("100.00") not in book.bids

    def test_primer_evento_puede_abarcar_el_lastupdateid(self) -> None:
        """Sección oficial de Binance: el primer evento aplicado solo necesita
        cumplir U <= lastUpdateId+1 <= u, no una igualdad exacta."""

        book = LocalOrderBook("BTCUSDT")
        book.load_snapshot(100, [], [])
        state = book.apply_event(_event(95, 105, [("50.00", "1.0")], []))
        assert state == OrderBookSyncState.SYNCHRONIZED
        assert book.last_update_id == 105


class TestBufferingAntesDeInstantanea:
    def test_eventos_recibidos_antes_de_la_instantanea_se_almacenan_y_replican(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.apply_event(_event(90, 95, [("10.00", "1.0")], []))
        book.apply_event(_event(96, 101, [("10.00", "2.0")], []))
        assert book.state == OrderBookSyncState.AWAITING_SNAPSHOT

        book.load_snapshot(100, [], [])
        assert book.state == OrderBookSyncState.SYNCHRONIZED
        assert book.bids[Decimal("10.00")] == Decimal("2.0")
        assert book.last_update_id == 101

    def test_eventos_anteriores_a_la_instantanea_se_descartan(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.apply_event(_event(50, 90, [("1.00", "9.0")], []))  # todo esto es viejo
        book.load_snapshot(100, [(Decimal("1.00"), Decimal("1.0"))], [])
        assert book.state == OrderBookSyncState.SYNCHRONIZED
        # El evento viejo no debió aplicarse: se conserva el valor de la instantánea.
        assert book.bids[Decimal("1.00")] == Decimal("1.0")


class TestDeteccionDeHuecos:
    def test_hueco_en_vivo_marca_el_libro_como_inconsistente(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.load_snapshot(100, [], [])
        book.apply_event(_event(101, 101, [], []))

        state = book.apply_event(_event(105, 106, [], []))  # salta 102-104
        assert state == OrderBookSyncState.GAP_DETECTED

    def test_libro_inconsistente_ignora_eventos_nuevos_hasta_resincronizar(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.load_snapshot(100, [(Decimal("1.00"), Decimal("5.0"))], [])
        book.apply_event(_event(105, 106, [], []))  # provoca un hueco
        assert book.state == OrderBookSyncState.GAP_DETECTED

        book.apply_event(_event(107, 107, [("1.00", "999.0")], []))
        assert book.state == OrderBookSyncState.GAP_DETECTED
        assert book.bids[Decimal("1.00")] == Decimal("5.0")  # no se tocó

    def test_hueco_al_cargar_instantanea_no_deja_datos_a_medias(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.apply_event(_event(200, 205, [], []))  # muy por delante del snapshot
        book.load_snapshot(100, [], [])
        assert book.state == OrderBookSyncState.GAP_DETECTED

    def test_resync_reinicia_el_estado_por_completo(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.load_snapshot(100, [(Decimal("1.00"), Decimal("5.0"))], [])
        book.apply_event(_event(105, 106, [], []))
        assert book.state == OrderBookSyncState.GAP_DETECTED

        book.reset_for_resync()
        assert book.state == OrderBookSyncState.AWAITING_SNAPSHOT
        assert book.bids == {}
        assert book.last_update_id is None

        book.load_snapshot(200, [(Decimal("2.00"), Decimal("1.0"))], [])
        assert book.state == OrderBookSyncState.SYNCHRONIZED
        assert book.best_bid == (Decimal("2.00"), Decimal("1.0"))


class TestNivelesDePrecio:
    def test_cantidad_cero_elimina_el_nivel(self) -> None:
        book = LocalOrderBook("BTCUSDT")
        book.load_snapshot(1, [(Decimal("10"), Decimal("1"))], [(Decimal("11"), Decimal("1"))])
        book.apply_event(_event(2, 2, [("10", "0")], [("11", "0")]))
        assert book.best_bid is None
        assert book.best_ask is None

    def test_from_raw_convierte_el_payload_binance(self) -> None:
        payload = {
            "e": "depthUpdate",
            "E": 1672515782136,
            "s": "BTCUSDT",
            "U": 157,
            "u": 160,
            "b": [["0.0024", "10"]],
            "a": [["0.0026", "100"]],
        }
        event = DepthUpdateEvent.from_raw(payload)
        assert event.first_update_id == 157
        assert event.final_update_id == 160
        assert event.bids == ((Decimal("0.0024"), Decimal("10")),)
        assert event.asks == ((Decimal("0.0026"), Decimal("100")),)
