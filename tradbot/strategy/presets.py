from tradbot.strategy.signals import SignalGenerator, StrategyConfig


STRATEGY_PRESETS: dict[str, StrategyConfig] = {
    "conservative": StrategyConfig(
        rsi_buy_min=48,
        rsi_buy_max=64,
        rsi_sell_min=72,
        volume_ratio_min=1.0,
    ),
    "balanced": StrategyConfig(),
    "aggressive": StrategyConfig(
        rsi_buy_min=40,
        rsi_buy_max=74,
        rsi_sell_min=80,
        volume_ratio_min=0.65,
    ),
}


def get_strategy_generator(name: str) -> SignalGenerator:
    try:
        return SignalGenerator(STRATEGY_PRESETS[name])
    except KeyError as exc:
        supported = ", ".join(sorted(STRATEGY_PRESETS))
        raise ValueError(f"Unknown strategy {name!r}. Supported strategies: {supported}") from exc
