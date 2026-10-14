from calendar import monthrange
from datetime import datetime


def add_calendar_months(start: datetime, months: int) -> datetime:
    if not 1 <= months <= 12:
        raise ValueError("Authorization duration must be between 1 and 12 calendar months.")
    month_index = start.month - 1 + months
    year, month = start.year + month_index // 12, month_index % 12 + 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))
