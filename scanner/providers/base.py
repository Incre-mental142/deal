"""Provider base class and errors."""


class ProviderError(Exception):
    pass


class QuotaExceeded(ProviderError):
    """Monthly API quota exhausted (Amadeus 429/38195)."""


class BaseProvider:
    name = "base"
    counts_calls = False  # True if each search consumes API quota
    calls = 0             # providers self-count API calls for budget accounting

    def search(self, origin: str, dest_cfg: dict, pair) -> tuple[list, dict]:
        """Return (list[RawOffer], meta) where meta may carry 'typical' fare."""
        raise NotImplementedError

    def finish(self) -> None:
        pass
