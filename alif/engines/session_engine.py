from datetime import datetime

from domain.enums import Session


class SessionEngine:

    def determine_session(
        self,
        timestamp: datetime
    ) -> Session:

        hour = timestamp.hour

        if 0 <= hour < 8:
            return Session.ASIA

        if 8 <= hour < 13:
            return Session.LONDON

        if 13 <= hour < 17:
            return Session.OVERLAP

        return Session.NEW_YORK