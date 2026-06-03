import sqlite3


class Database:

    def __init__(self, db_name: str):
        self.db_name = db_name
        self.connection = None

    def connect(self):

        self.connection = sqlite3.connect(
            self.db_name
        )

        return self.connection

    def initialize(self):

        cursor = self.connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS candles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume REAL,
                spread REAL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS swings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                price REAL NOT NULL,
                swing_type TEXT NOT NULL,
                classification TEXT NOT NULL,
                strength REAL NOT NULL,
                session TEXT NOT NULL
            )
            """
        )

        self.connection.commit()

    def close(self):

        if self.connection:
            self.connection.close()