from tradbot.config import Settings


def test_symbols_parse_from_csv() -> None:
    settings = Settings(trading_symbols="btcusdt, ethusdt")

    assert settings.trading_symbols == ["BTCUSDT", "ETHUSDT"]


def test_real_trading_requires_two_flags() -> None:
    paper_settings = Settings(trading_mode="paper", enable_real_trading=True)
    real_without_flag = Settings(trading_mode="real", enable_real_trading=False)
    real_with_flag = Settings(trading_mode="real", enable_real_trading=True)

    assert paper_settings.real_trading_allowed is False
    assert real_without_flag.real_trading_allowed is False
    assert real_with_flag.real_trading_allowed is True
