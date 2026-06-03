from infrastructure.config.config_manager import (
    ConfigManager
)

from infrastructure.database.database import (
    Database
)

from infrastructure.logging.logger import (
    setup_logger
)


class Bootstrap:

    def __init__(self):

        self.config = None

        self.logger = None

        self.database = None

    def initialize(self):

        config_manager = ConfigManager(
            "config/settings.yaml"
        )

        self.config = config_manager.load()

        self.logger = setup_logger(
            name="ALIF",
            log_file=self.config["logging"]["file"],
            level=self.config["logging"]["level"]
        )

        self.database = Database(
            self.config["database"]["name"]
        )

        self.database.connect()

        self.database.initialize()

        self.logger.info(
            "ALIF initialized successfully."
        )

        return self