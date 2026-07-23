"""Entrenamiento y evaluación de modelos (fase 8, secciones 20-24).

Separado de `app/services/` porque este paquete habla con datos históricos a
granel (miles de mercados liquidados, velas de Binance/Kalshi) en vez de con
la base de datos operativa de KalshiGuard — un entrenamiento no debe competir
por el mismo tipo de conexión que la API en vivo.
"""

from __future__ import annotations
