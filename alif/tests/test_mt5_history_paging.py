from infrastructure.mt5.connector import MT5Connector


def test_paged_history_rejects_invalid_limits_before_touching_mt5() -> None:
    connector = MT5Connector()

    for max_count, page_size in ((0, 10_000), (1, 0)):
        try:
            connector.get_available_historical_candles("XAUUSD", "M5", max_count, page_size)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid paging limits must be rejected")
