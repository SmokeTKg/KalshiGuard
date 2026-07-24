"""Configuración tipada de la aplicación, validada al inicio (sección 13 del plan)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Aplicación
    app_env: str = Field(default="development")
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)
    log_level: str = Field(default="INFO")
    cors_allowed_origins: str = Field(default="http://localhost:5173")

    # Base de datos
    database_url: str = Field(default="sqlite+aiosqlite:///./data/kalshiguard.db")

    # Kalshi (solo lectura pública). Verificado contra docs.kalshi.com el 2026-07-22:
    # el host recomendado actual es external-api.kalshi.com (el host de
    # api.elections.kalshi.com sigue funcionando, solo por compatibilidad).
    kalshi_base_url: str = Field(default="https://external-api.kalshi.com/trade-api/v2")
    # KALSHI_WS_URL existe por la sección 13, pero KalshiGuard no lo usa: toda la
    # API de WebSocket de Kalshi exige autenticación incluso para canales de datos
    # públicos, y la sección 9.1 prohíbe usar endpoints privados. Ver
    # docs/DECISIONES_ARQUITECTONICAS.md y docs/FUENTES_DE_DATOS.md.
    kalshi_ws_url: str = Field(default="wss://external-api-ws.kalshi.com/trade-api/ws/v2")
    kalshi_readonly_api_key_id: str = Field(default="")
    kalshi_readonly_private_key_path: str = Field(default="")

    # Binance (público)
    binance_base_url: str = Field(default="https://api.binance.com")
    binance_ws_url: str = Field(default="wss://stream.binance.com:9443")

    # Frecuencias
    market_refresh_seconds: int = Field(default=60, gt=0)
    decision_refresh_seconds: int = Field(default=15, gt=0)
    outcome_resolution_seconds: int = Field(default=120, gt=0)

    # Programación de la evaluación de señales (operación): en producción el
    # ciclo de decisión NO corre cada `decision_refresh_seconds`, sino solo en
    # estos minutos de cada hora — una evaluación cada 15 minutos, un minuto
    # antes del cierre de cada intervalo. La ingesta de datos sigue siendo
    # continua (para mantener el precio y el estado en vivo); lo que se limita
    # a estos minutos es la generación de la señal, no la recolección de datos.
    # `decision_refresh_seconds` se conserva para pruebas y otros modos.
    decision_schedule_minutes: str = Field(default="14,29,44,59")

    # Tareas periódicas (sección 43: "Poder desactivarse por configuración").
    enable_background_jobs: bool = Field(default=True)
    binance_tick_seconds: int = Field(default=5, gt=0)
    binance_orderbook_refresh_seconds: int = Field(default=10, gt=0)
    binance_candles_refresh_seconds: int = Field(default=30, gt=0)

    # Calidad y riesgo
    stale_binance_seconds: int = Field(default=10, gt=0)
    # Debe ser mayor que MARKET_REFRESH_SECONDS (60 por defecto): las
    # cotizaciones de Kalshi se obtienen por sondeo, así que su antigüedad
    # normal oscila entre 0 y el intervalo de sondeo. Un umbral menor que el
    # intervalo (el antiguo valor por defecto, 30) marcaba como atrasada una
    # fracción de cada ciclo con datos perfectamente sanos — ver
    # docs/LIMITACIONES.md ("sondeo, no tiempo real").
    stale_kalshi_seconds: int = Field(default=90, gt=0)
    min_market_depth: int = Field(default=50, ge=0)
    max_market_spread: float = Field(default=0.05, gt=0)
    min_edge_points: float = Field(default=5, ge=0)
    min_model_probability: float = Field(default=0.55, gt=0.5, lt=1.0)
    max_allowed_uncertainty: float = Field(default=0.15, gt=0, lt=1.0)
    min_seconds_to_close: int = Field(default=120, ge=0)
    max_seconds_to_close: int = Field(default=604_800, gt=0)

    # Modelos y datos
    model_directory: str = Field(default="./data/models")
    data_retention_days: int = Field(default=365, gt=0)

    # Deriva (sección 25) — todas las comparaciones exigen al menos
    # `drift_min_sample_size` observaciones en cada ventana antes de arriesgar
    # una severidad; con menos, se reporta honestamente "sin datos
    # suficientes" (NONE), nunca una deriva inventada.
    drift_min_sample_size: int = Field(default=10, gt=0)
    drift_recent_window_days: int = Field(default=3, gt=0)
    drift_baseline_window_days: int = Field(default=30, gt=0)
    drift_calibration_ratio_minor: float = Field(default=1.2, gt=1.0)
    drift_calibration_ratio_severe: float = Field(default=1.5, gt=1.0)
    drift_rate_delta_minor: float = Field(default=0.15, gt=0, lt=1.0)
    drift_rate_delta_severe: float = Field(default=0.30, gt=0, lt=1.0)
    drift_min_expected_open_markets: int = Field(default=20, ge=0)

    @field_validator("app_env")
    @classmethod
    def _validate_env(cls, value: str) -> str:
        allowed = {"development", "test", "production"}
        if value not in allowed:
            raise ValueError(f"APP_ENV debe ser uno de {sorted(allowed)}, recibido: {value!r}")
        return value

    @field_validator("decision_schedule_minutes")
    @classmethod
    def _validate_schedule_minutes(cls, value: str) -> str:
        parts = [part.strip() for part in value.split(",") if part.strip()]
        if not parts:
            raise ValueError("DECISION_SCHEDULE_MINUTES no puede estar vacío")
        for part in parts:
            if not part.isdigit() or not 0 <= int(part) <= 59:
                raise ValueError(
                    "DECISION_SCHEDULE_MINUTES: cada minuto debe ser un entero entre 0 y 59, "
                    f"recibido {part!r}"
                )
        return value

    @property
    def decision_schedule_minutes_list(self) -> list[int]:
        """Los minutos de `decision_schedule_minutes` como enteros ordenados y
        sin duplicados — lo que consume el frontend para el contador de la
        próxima evaluación."""

        return sorted({int(part.strip()) for part in self.decision_schedule_minutes.split(",")})

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    def ensure_model_directory(self) -> Path:
        path = Path(self.model_directory)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.min_seconds_to_close >= settings.max_seconds_to_close:
        raise ValueError(
            "MIN_SECONDS_TO_CLOSE debe ser menor que MAX_SECONDS_TO_CLOSE "
            f"(recibido {settings.min_seconds_to_close} >= {settings.max_seconds_to_close})"
        )
    if settings.drift_calibration_ratio_minor >= settings.drift_calibration_ratio_severe:
        raise ValueError(
            "DRIFT_CALIBRATION_RATIO_MINOR debe ser menor que DRIFT_CALIBRATION_RATIO_SEVERE"
        )
    if settings.drift_rate_delta_minor >= settings.drift_rate_delta_severe:
        raise ValueError("DRIFT_RATE_DELTA_MINOR debe ser menor que DRIFT_RATE_DELTA_SEVERE")
    return settings
