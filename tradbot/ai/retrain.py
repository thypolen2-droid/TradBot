from dataclasses import asdict, dataclass

from tradbot.ai.dataset import DatasetBuilder
from tradbot.ai.service import AiService
from tradbot.config import Settings


@dataclass(frozen=True)
class RetrainResult:
    symbol: str
    interval: str
    trained: bool
    rows: int
    reason: str
    metrics: dict[str, object] | None = None


class AutoRetrainService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.ai = AiService(settings)

    def run(
        self,
        symbols: list[str] | None = None,
        interval: str | None = None,
        limit: int = 20_000,
        horizon: int = 3,
        target_return_threshold: float = 0.005,
        min_rows: int = 50,
    ) -> list[dict[str, object]]:
        active_symbols = [symbol.upper() for symbol in (symbols or self.settings.trading_symbols)]
        active_interval = interval or self.settings.default_interval
        results: list[RetrainResult] = []
        for symbol in active_symbols:
            rows = DatasetBuilder(self.settings).build(symbol, active_interval, limit, horizon, target_return_threshold)
            if len(rows) < min_rows:
                results.append(
                    RetrainResult(
                        symbol=symbol,
                        interval=active_interval,
                        trained=False,
                        rows=len(rows),
                        reason=f"Need at least {min_rows} rows",
                    )
                )
                continue
            try:
                metrics = self.ai.train(symbol, active_interval, limit, horizon, target_return_threshold)
            except ValueError as exc:
                results.append(
                    RetrainResult(
                        symbol=symbol,
                        interval=active_interval,
                        trained=False,
                        rows=len(rows),
                        reason=str(exc),
                    )
                )
                continue
            results.append(
                RetrainResult(
                    symbol=symbol,
                    interval=active_interval,
                    trained=True,
                    rows=len(rows),
                    reason="trained",
                    metrics=metrics.__dict__,
                )
            )
        return [asdict(result) for result in results]
