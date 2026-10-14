from datetime import datetime, timezone

import pytest

from domain.enums import ResearchExperimentStatus
from domain.research_experiment import ResearchExperiment
from infrastructure.database.database import Database
from repositories.research_experiment_repository import ResearchExperimentRepository
from reports.research_experiment_report import ResearchExperimentReport


def experiment(status: ResearchExperimentStatus = ResearchExperimentStatus.DRAFT) -> ResearchExperiment:
    return ResearchExperiment(
        "xauusd-m5-fvg-ob-confluence-v1", "v1", "FVG_ORDER_BLOCK_CONFLUENCE", "Disabled research", status,
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def test_registry_keeps_draft_experiment_idempotently() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = ResearchExperimentRepository(database.connection)

    repository.ensure_draft(experiment())
    repository.ensure_draft(experiment())
    saved = repository.list_all()

    assert saved == [experiment()]
    assert "excluded from the current validator" in ResearchExperimentReport().render(saved)


def test_registry_refuses_automatic_activation() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()

    with pytest.raises(ValueError, match="DRAFT"):
        ResearchExperimentRepository(database.connection).ensure_draft(experiment(ResearchExperimentStatus.LOCKED))
