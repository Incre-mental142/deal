"""Provider factory."""

from .amadeus import AmadeusProvider
from .base import BaseProvider, ProviderError, QuotaExceeded
from .demo import DemoProvider
from .travelpayouts import TravelpayoutsProvider

__all__ = [
    "AmadeusProvider", "DemoProvider", "TravelpayoutsProvider", "BaseProvider",
    "ProviderError", "QuotaExceeded", "build_provider",
]


def build_provider(
    provider: str,
    cfg: dict,
    client_id: str | None = None,
    client_secret: str | None = None,
    tp_token: str | None = None,
    env: str = "test",
    scan_date: str = "",
) -> BaseProvider:
    if provider == "demo":
        return DemoProvider(cfg, scan_date)
    if provider == "travelpayouts":
        if not tp_token:
            raise ProviderError(
                "Travelpayouts provider selected but TRAVELPAYOUTS_TOKEN is not set"
            )
        return TravelpayoutsProvider(
            tp_token,
            cfg,
            fx_fallback=float(cfg.get("fx", {}).get("usd_inr_fallback", 88.0)),
        )
    if provider == "amadeus":
        if not client_id or not client_secret:
            raise ProviderError(
                "Amadeus provider selected but AMADEUS_CLIENT_ID / "
                "AMADEUS_CLIENT_SECRET are not set"
            )
        return AmadeusProvider(
            client_id=client_id,
            client_secret=client_secret,
            env=env,
            sleep_s=float(cfg["scan"].get("sleep_between_calls_s", 0.35)),
            max_layover_h=float(cfg["scan"].get("max_layover_hours", 14)),
            min_layover_m=int(cfg["scan"].get("min_layover_minutes", 60)),
        )
    raise ProviderError(f"Unknown provider: {provider}")
