from pathlib import Path
import yaml


class ConfigManager:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self._config = {}

    def load(self) -> dict:

        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Configuration file not found: {self.config_path}"
            )

        with open(self.config_path, "r", encoding="utf-8") as file:
            self._config = yaml.safe_load(file)

        return self._config

    @property
    def config(self) -> dict:
        return self._config