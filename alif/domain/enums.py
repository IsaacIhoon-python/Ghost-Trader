from enum import Enum


class Session(Enum):
    ASIA = "ASIA"
    LONDON = "LONDON"
    NEW_YORK = "NEW_YORK"
    OVERLAP = "OVERLAP"


class VolatilityState(Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    EXTREME = "EXTREME"


class SwingType(Enum):
    HIGH = "HIGH"
    LOW = "LOW"


class SwingClassification(Enum):
    MINOR = "MINOR"
    INTERMEDIATE = "INTERMEDIATE"
    MAJOR = "MAJOR"


class TrendState(Enum):
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    RANGE = "RANGE"


class LiquidityType(Enum):
    SWING_HIGH = "SWING_HIGH"
    SWING_LOW = "SWING_LOW"
    EQUAL_HIGH = "EQUAL_HIGH"
    EQUAL_LOW = "EQUAL_LOW"
    DAILY_HIGH = "DAILY_HIGH"
    DAILY_LOW = "DAILY_LOW"
    WEEKLY_HIGH = "WEEKLY_HIGH"
    WEEKLY_LOW = "WEEKLY_LOW"


class LiquidityStatus(Enum):
    ACTIVE = "ACTIVE"
    TOUCHED = "TOUCHED"
    TAKEN = "TAKEN"
    SWEPT = "SWEPT"
    EXPIRED = "EXPIRED"


class PathType(Enum):
    IMMEDIATE_EXPANSION = "IMMEDIATE_EXPANSION"
    RETRACE_THEN_EXPAND = "RETRACE_THEN_EXPAND"
    DOUBLE_SWEEP = "DOUBLE_SWEEP"
    FAILED_MSS = "FAILED_MSS"
    FULL_REVERSAL = "FULL_REVERSAL"


class TradeDirection(Enum):
    LONG = "LONG"
    SHORT = "SHORT"


class CRTSetupStatus(Enum):
    READY = "READY"
    INVALIDATED = "INVALIDATED"
    EXPIRED = "EXPIRED"


class OrderBlockStatus(Enum):
    ACTIVE = "ACTIVE"
    MITIGATED = "MITIGATED"
    INVALIDATED = "INVALIDATED"


class FairValueGapStatus(Enum):
    ACTIVE = "ACTIVE"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"


class ResearchExperimentStatus(Enum):
    DRAFT = "DRAFT"
    LOCKED = "LOCKED"
    RETIRED = "RETIRED"


class StructureType(Enum):
    THREE_CANDLE_BOS = "THREE_CANDLE_BOS"
    MSS = "MSS"


class EventOutcomeStatus(Enum):
    TARGET = "TARGET"
    INVALIDATED = "INVALIDATED"
    AMBIGUOUS = "AMBIGUOUS"
    OPEN = "OPEN"
