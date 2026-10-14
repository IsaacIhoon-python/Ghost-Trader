from collections.abc import Sequence

from domain.research_experiment import ResearchExperiment


class ResearchExperimentReport:
    def render(self, experiments: Sequence[ResearchExperiment]) -> str:
        lines = ["RESEARCH EXPERIMENT REGISTRY", "=" * 86]
        if not experiments:
            return "\n".join(lines + ["No future research experiments are registered."])
        lines.append("status   experiment id                              family")
        for experiment in experiments:
            lines.append(
                f"{experiment.status.value:<8} {experiment.experiment_id:<42} {experiment.strategy_family}"
            )
        lines.append("DRAFT entries are disabled and excluded from the current validator and all execution paths.")
        return "\n".join(lines)
