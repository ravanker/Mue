from day_planner.config import configure_logging

if __name__ == "__main__":
    configure_logging()

    from day_planner.app import run

    run()
