from dataclasses import dataclass

from domain.candle import Candle
from domain.enums import TradeDirection
from domain.liquidity_event import LiquidityEvent
from domain.trade import ContractSpec, SimulatedTrade


@dataclass(frozen=True, slots=True)
class BacktestConfig:
    initial_balance: float = 10_000.0
    volume: float = 0.01
    slippage_points: float = 1.0
    commission_per_lot_round_trip: float = 0.0
    max_open_positions: int = 1

    def __post_init__(self) -> None:
        if self.initial_balance <= 0 or self.volume <= 0 or self.max_open_positions != 1:
            raise ValueError("Backtest requires positive capital/volume and one-position chronological replay.")
        if self.slippage_points < 0 or self.commission_per_lot_round_trip < 0:
            raise ValueError("Slippage and commission cannot be negative.")


class EventDrivenBacktester:
    """Replay research events chronologically with costs; it never calls an order API."""

    def __init__(self, config: BacktestConfig | None = None) -> None:
        self.config = config or BacktestConfig()

    def run(
        self, candles: tuple[Candle, ...], events: list[LiquidityEvent], contract: ContractSpec
    ) -> list[SimulatedTrade]:
        indexed = {candle.timestamp: index for index, candle in enumerate(candles)}
        trades: list[SimulatedTrade] = []
        if not candles:
            return []
        available_at = None
        equity = self.config.initial_balance
        for event in sorted(events, key=lambda item: (item.first_known_at, item.event_id)):
            index = indexed.get(event.first_known_at)
            if index is None or (available_at is not None and event.first_known_at <= available_at):
                continue
            trade = self._simulate(candles, index, event, contract, equity)
            trades.append(trade)
            if trade.exit_price is not None:
                available_at = trade.exited_at
                equity += trade.net_pnl
        return trades

    def _simulate(self, candles, signal_index, event, contract, equity):
        direction = event.direction
        signal_candle = candles[signal_index]
        spread = max(0.0, signal_candle.spread) * contract.point
        slippage = self.config.slippage_points * contract.point
        entry = event.entry_price + (spread / 2 + slippage if direction is TradeDirection.LONG else -(spread / 2 + slippage))
        margin = contract.contract_size * self.config.volume * entry / contract.leverage
        commission = self.config.volume * self.config.commission_per_lot_round_trip
        invalid_geometry = (
            direction is TradeDirection.LONG and not (event.stop_price < entry < event.target_price)
        ) or (
            direction is TradeDirection.SHORT and not (event.target_price < entry < event.stop_price)
        )
        if invalid_geometry:
            return SimulatedTrade(event.event_id, direction, event.first_known_at, None, entry, None, event.stop_price, event.target_price, 0.0, 0.0, 0.0, margin, "REJECTED_GEOMETRY")
        if margin > equity:
            return SimulatedTrade(event.event_id, direction, event.first_known_at, None, entry, None, event.stop_price, event.target_price, 0.0, 0.0, 0.0, margin, "REJECTED_MARGIN")
        for candle in candles[signal_index + 1 :]:
            target_hit = candle.high >= event.target_price if direction is TradeDirection.LONG else candle.low <= event.target_price
            stop_hit = candle.low <= event.stop_price if direction is TradeDirection.LONG else candle.high >= event.stop_price
            if target_hit and stop_hit:
                return SimulatedTrade(event.event_id, direction, event.first_known_at, candle.timestamp, entry, None, event.stop_price, event.target_price, 0.0, 0.0, 0.0, margin, "AMBIGUOUS", True)
            if target_hit or stop_hit:
                raw_exit = event.target_price if target_hit else event.stop_price
                exit_spread = max(0.0, candle.spread) * contract.point
                exit_cost = exit_spread / 2 + slippage
                exit_price = raw_exit - exit_cost if direction is TradeDirection.LONG else raw_exit + exit_cost
                gross = (exit_price - entry) * contract.contract_size * self.config.volume
                if direction is TradeDirection.SHORT:
                    gross *= -1
                gross = round(gross, 10)
                net = round(gross - commission, 10)
                return SimulatedTrade(event.event_id, direction, event.first_known_at, candle.timestamp, entry, exit_price, event.stop_price, event.target_price, gross, commission, net, margin, "TARGET" if target_hit else "STOP")
        return SimulatedTrade(event.event_id, direction, event.first_known_at, None, entry, None, event.stop_price, event.target_price, 0.0, 0.0, 0.0, margin, "OPEN")
