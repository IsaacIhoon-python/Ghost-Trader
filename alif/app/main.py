from app.bootstrap import Bootstrap


def main():

    bootstrap = Bootstrap()

    bootstrap.initialize()

    print("=" * 50)
    print("ALIF RESEARCH CORE")
    print("=" * 50)

    print(
        f"Environment: "
        f"{bootstrap.config['app']['environment']}"
    )

    print(
        f"Symbol: "
        f"{bootstrap.config['trading']['symbol']}"
    )

    print(
        f"Timeframe: "
        f"{bootstrap.config['trading']['timeframe']}"
    )

    print("=" * 50)

    bootstrap.database.close()


if __name__ == "__main__":
    main()