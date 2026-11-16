from datetime import datetime, timedelta, timezone

from domain.candle import Candle
from domain.pre_registration import PreRegistration
from domain.trade import SimulatedTrade
from domain.enums import TradeDirection
from reports.candidate_validation_report import CandidateValidationReport
from research.candidate_validation import evaluate_pre_registered_candidate


UTC = timezone.utc


def test_candidate_validation_uses_the_pre_registered_start_not_a_new_split() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = tuple(Candle(start + timedelta(minutes=5 * index), 3000, 3001, 2999, 3000) for index in range(6))
    registration = PreRegistration("candidate", "parent", "study", "hash", "{}", candles[3].timestamp, 1, 0.0, "test", start)
    before = SimulatedTrade("before", TradeDirection.LONG, candles[2].timestamp, candles[2].timestamp, 3000, 3001, 2999, 3001, 5, 0, 5, 1, "TARGET")
    after = SimulatedTrade("after", TradeDirection.LONG, candles[3].timestamp, candles[4].timestamp, 3000, 2999, 2999, 3001, -3, 0, -3, 1, "STOP")

    result = evaluate_pre_registered_candidate(candles, (before, after), registration, 100)

    assert result is not None
    assert result.out_of_sample.closed_trades == 1
    assert result.out_of_sample.net_pnl == -3
    assert not result.passed
    assert "no signal" in CandidateValidationReport().render(registration, result)
