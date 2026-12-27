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
                    timestamp=datetime.fromtimestamp(int(rate["time"]), tz=timezone.utc),
                    open=float(rate["open"]),
                    high=float(rate["high"]),
                    low=float(rate["low"]),
                    close=float(rate["close"]),
                    volume=float(rate["tick_volume"]),
                    spread=float(rate["spread"]),
                )
            )

        return candles

    def get_available_historical_candles(
        self,
        symbol: str,
        timeframe: str,
        max_count: int,
        page_size: int = 10_000,
    ) -> list[Candle]:
        """Read as much completed history as the MT5 terminal makes available.

        MT5 terminals can reject one very large ``copy_rates_from_pos`` request,
        even where the same history is available in smaller pages.  This method
        never requests the forming bar and stops normally once the terminal has
        no older page.  It does not use order, position, or account APIs.
        """
        if timeframe not in TIMEFRAME_MAP:
            raise ValueError(f"Unsupported MT5 timeframe: {timeframe}")
        if max_count < 1:
            raise ValueError("max_count must be positive.")
        if page_size < 1:
            raise ValueError("page_size must be positive.")

        rates_by_timestamp = {}
        start_position = 1
        while len(rates_by_timestamp) < max_count:
            requested = min(page_size, max_count - len(rates_by_timestamp))
            rates = mt5.copy_rates_from_pos(
                symbol,
                TIMEFRAME_MAP[timeframe],
                start_position,
                requested,
            )
            if rates is None or len(rates) == 0:
                break
            for rate in rates:
                rates_by_timestamp[int(rate["time"])] = rate
            returned = len(rates)
            if returned < requested:
                break
            start_position += returned

        if not rates_by_timestamp:
            raise RuntimeError(
                f"MT5 could not load {symbol} {timeframe} completed candles: {mt5.last_error()}"
            )

        return [
            Candle(
                timestamp=datetime.fromtimestamp(timestamp, tz=timezone.utc),
                open=float(rate["open"]),
                high=float(rate["high"]),
                low=float(rate["low"]),
                close=float(rate["close"]),
                volume=float(rate["tick_volume"]),
                spread=float(rate["spread"]),
            )
            for timestamp, rate in sorted(rates_by_timestamp.items())
        ]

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

    def is_demo_account(self) -> bool:
        account = mt5.account_info()
        if account is None:
            raise RuntimeError(f"MT5 could not load account details: {mt5.last_error()}")
        demo_mode = getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", 0)
        return int(getattr(account, "trade_mode", -1)) == int(demo_mode)

    def discover_symbol(self, base_symbol: str = "XAUUSD") -> str:
        """Resolve exact broker symbol including optional suffix (e.g. XAUUSDm, XAUUSD.)."""
        exact = mt5.symbol_info(base_symbol)
        if exact is not None:
            return base_symbol
        candidates = mt5.symbols_get(group=f"*{base_symbol}*") or ()
        names = sorted(info.name for info in candidates if getattr(info, "name", "").upper().startswith(base_symbol.upper()))
        if not names:
            raise RuntimeError(f"No broker symbol matching '{base_symbol}' was found in MT5.")
        return names[0]

    def discover_filling_mode(self, symbol: str) -> int:
        """Return a supported MT5 order filling constant for ``symbol``."""
        info = mt5.symbol_info(symbol)
        if info is None:
            raise RuntimeError(f"MT5 could not load symbol info for {symbol}: {mt5.last_error()}")
        return select_filling_mode(mt5, getattr(info, "filling_mode", 0))


def select_filling_mode(mt5_module, filling_mask: int) -> int:
    """Choose a broker-supported filling mode from ``symbol_info.filling_mode`` bitmask."""
    # MT5 symbol filling bitmask: 1=FOK, 2=IOC; otherwise RETURN.
    if filling_mask & 1:
        return mt5_module.ORDER_FILLING_FOK
    if filling_mask & 2:
        return mt5_module.ORDER_FILLING_IOC
    return mt5_module.ORDER_FILLING_RETURN
