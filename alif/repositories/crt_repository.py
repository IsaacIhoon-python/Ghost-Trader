from datetime import datetime

from domain.crt import CRTSetup, PriceRange
from domain.enums import CRTSetupStatus, StructureType, TradeDirection


class CRTRepository:
    def __init__(self, connection) -> None:
        self.connection = connection

    def save_many(self, setups: list[CRTSetup]) -> None:
        with self.connection:
            self.connection.executemany(
                """
                INSERT INTO crt_setups VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                ON CONFLICT(setup_id) DO UPDATE SET
                    status=excluded.status, entry_price=excluded.entry_price,
                    stop_loss=excluded.stop_loss, target_price=excluded.target_price,
                    expires_at=excluded.expires_at, invalidated_at=excluded.invalidated_at
                """,
                [self._row(setup) for setup in setups],
            )

    def ready(self) -> list[CRTSetup]:
        rows = self.connection.execute(
            "SELECT * FROM crt_setups WHERE status = ? ORDER BY detected_at, setup_id",
            (CRTSetupStatus.READY.value,),
        ).fetchall()
        return [self._to_setup(row) for row in rows]

    @staticmethod
    def _row(setup: CRTSetup) -> tuple:
        daily, london = setup.daily_range, setup.london_range
        return (
            setup.setup_id, setup.symbol, setup.timeframe, setup.direction.value, setup.status.value,
            daily.started_at.isoformat(), daily.ended_at.isoformat(), daily.high, daily.low,
            london.started_at.isoformat(), london.ended_at.isoformat(), london.high, london.low,
            setup.sweep_at.isoformat(), setup.sweep_price, setup.structure_at.isoformat(),
            setup.structure_type.value, setup.fvg_lower, setup.fvg_upper, setup.entry_price,
            setup.stop_loss, setup.target_price, setup.detected_at.isoformat(), setup.expires_at.isoformat(),
            None if setup.invalidated_at is None else setup.invalidated_at.isoformat(),
        )

    @staticmethod
    def _to_setup(row) -> CRTSetup:
        parse = datetime.fromisoformat
        return CRTSetup(
            setup_id=row["setup_id"], symbol=row["symbol"], timeframe=row["timeframe"],
            direction=TradeDirection(row["direction"]), status=CRTSetupStatus(row["status"]),
            daily_range=PriceRange(parse(row["daily_started_at"]), parse(row["daily_ended_at"]), row["daily_high"], row["daily_low"]),
            london_range=PriceRange(parse(row["london_started_at"]), parse(row["london_ended_at"]), row["london_high"], row["london_low"]),
            sweep_at=parse(row["sweep_at"]), sweep_price=row["sweep_price"], structure_at=parse(row["structure_at"]),
            structure_type=StructureType(row["structure_type"]), fvg_lower=row["fvg_lower"], fvg_upper=row["fvg_upper"],
            entry_price=row["entry_price"], stop_loss=row["stop_loss"], target_price=row["target_price"],
            detected_at=parse(row["detected_at"]), expires_at=parse(row["expires_at"]),
            invalidated_at=None if row["invalidated_at"] is None else parse(row["invalidated_at"]),
        )
