import hashlib
import hmac
import time
from urllib.parse import urlencode

import httpx

from tradbot.config import Settings
from tradbot.market_data.binance import BINANCE_SPOT_BASE_URL, BINANCE_SPOT_TESTNET_BASE_URL
from tradbot.security.credentials import get_binance_credentials, validate_real_trading_security


class BinanceTradingClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = BINANCE_SPOT_TESTNET_BASE_URL if settings.binance_testnet else BINANCE_SPOT_BASE_URL

    async def get_account(self) -> dict[str, object]:
        return await self._signed_request("GET", "/api/v3/account", {})

    async def place_market_order(self, symbol: str, side: str, quantity: float) -> dict[str, object]:
        params: dict[str, str | int | float] = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": "MARKET",
            "quantity": self._format_decimal(quantity),
        }
        return await self._signed_request("POST", "/api/v3/order", params)

    async def _signed_request(
        self,
        method: str,
        path: str,
        params: dict[str, str | int | float],
    ) -> dict[str, object]:
        if not self.settings.real_trading_allowed:
            raise RuntimeError("Real trading is disabled")
        security_issues = validate_real_trading_security(self.settings)
        if security_issues:
            raise RuntimeError("; ".join(security_issues))
        credentials = get_binance_credentials(self.settings)

        signed_params = dict(params)
        signed_params["timestamp"] = int(time.time() * 1000)
        signed_params["recvWindow"] = 5000
        query = urlencode(signed_params)
        signature = hmac.new(
            credentials.api_secret.encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        signed_params["signature"] = signature

        headers = {"X-MBX-APIKEY": credentials.api_key}
        async with httpx.AsyncClient(base_url=self.base_url, timeout=20.0, headers=headers) as client:
            response = await client.request(method, path, params=signed_params)
            response.raise_for_status()
            return response.json()

    def _format_decimal(self, value: float) -> str:
        return f"{value:.8f}".rstrip("0").rstrip(".")
