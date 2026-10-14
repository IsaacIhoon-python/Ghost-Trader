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
                    swing_id,
                    timestamp,
                    confirmed_at,
                    price,
                    swing_type,
                    classification,
                    strength,
                    session
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(swing_id) DO UPDATE SET
                    confirmed_at = excluded.confirmed_at,
                    price = excluded.price,
                    classification = excluded.classification,
                    strength = excluded.strength,
                    session = excluded.session
                """,
                (
                    swing.swing_id,
                    swing.timestamp.isoformat(),
                    swing.confirmed_at.isoformat(),
                    swing.price,
                    swing.swing_type.value,
                    swing.classification.value,
                    swing.strength,
                    swing.session.value
                )
            )

        self.connection.commit()
