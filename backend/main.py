import time

import api.central_bank_news as cb_news
import api.economic_api as economic_api
import api.treasury_yields as treasury_yields

INTERVAL_SECONDS = 15 * 60


def run():
    economic_api.db.create_db_and_tables()
    while True:
        for job in (
            economic_api.fetch_and_store_economic_events,
            cb_news.main,
            treasury_yields.fetch_and_store_treasury_yields,
        ):
            try:
                job()
            except Exception as exc:
                print(f"{job.__module__} failed: {exc}")
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    run()
