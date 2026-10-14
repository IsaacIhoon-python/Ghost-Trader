from datetime import datetime, timezone

import MetaTrader5 as mt5

from domain.candle import Candle
from domain.account_profile import AccountIdentity
from domain.trade import ContractSpec


TIMEFRAME_MAP = {
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
}


class MT5Connector:

    def __init__(self, terminal_path: str | None = None):
        self.terminal_path = terminal_path

    def initialize(self):

        options = {"timeout": 10_000}
        if self.terminal_path:
            options["path"] = self.terminal_path

        if not mt5.initialize(**options):
            raise RuntimeError(f"Failed to initialize MT5: {mt5.last_error()}")

        return True

    def shutdown(self):

        mt5.shutdown()

    def get_historical_candles(
        self,
        symbol: str,
        timeframe: str,
        count: int
    ) -> list[Candle]:

        if timeframe not in TIMEFRAME_MAP:
            raise ValueError(f"Unsupported MT5 timeframe: {timeframe}")

        rates = mt5.copy_rates_from_pos(
            symbol,
            TIMEFRAME_MAP[timeframe],
            1,
            count
        )

        if rates is None:
            raise RuntimeError(
                f"MT5 could not load {symbol} {timeframe} candles: {mt5.last_error()}"
            )

        candles = []

        for rate in rates:

            candles.append(
                Candle(
                    timestamp=datetime.fromtimestamp(rate["time"], tz=timezone.utc),
                    open=rate["open"],
                    high=rate["high"],
                    low=rate["low"],
                    close=rate["close"],
                    volume=rate["tick_volume"],
                    spread=rate["spread"]
                )
            )

        return candles

    def get_contract_spec(self, symbol: str) -> ContractSpec:
        info = mt5.symbol_info(symbol)
        account = mt5.account_info()
        if info is None or account is None:
            raise RuntimeError(f"MT5 could not load contract details for {symbol}: {mt5.last_error()}")
        return ContractSpec(
            symbol=symbol,
            point=info.point,
            contract_size=info.trade_contract_size,
            volume_min=info.volume_min,
            volume_max=info.volume_max,
            volume_step=info.volume_step,
            leverage=account.leverage,
        )

    def get_account_identity(self) -> AccountIdentity:
        account = mt5.account_info()
        if account is None:
            raise RuntimeError(f"MT5 could not load account identity: {mt5.last_error()}")
        return AccountIdentity(login=int(account.login), server=str(account.server))
