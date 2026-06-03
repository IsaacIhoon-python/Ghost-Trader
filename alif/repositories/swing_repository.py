class SwingRepository:

    def __init__(self, connection):

        self.connection = connection

    def save_many(self, swings):

        cursor = self.connection.cursor()

        for swing in swings:

            cursor.execute(
                """
                INSERT INTO swings
                (
                    timestamp,
                    price,
                    swing_type,
                    classification,
                    strength,
                    session
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    swing.timestamp.isoformat(),
                    swing.price,
                    swing.swing_type.value,
                    swing.classification.value,
                    swing.strength,
                    swing.session.value
                )
            )

        self.connection.commit()