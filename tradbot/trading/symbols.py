QUOTE_ASSETS = ("USDT", "USDC", "BUSD", "BTC", "ETH")


def split_symbol(symbol: str) -> tuple[str, str]:
    active_symbol = symbol.upper()
    for quote in QUOTE_ASSETS:
        if active_symbol.endswith(quote) and len(active_symbol) > len(quote):
            return active_symbol.removesuffix(quote), quote
    raise ValueError(f"Could not infer base/quote assets from symbol {symbol!r}")
