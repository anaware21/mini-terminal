import os
import time
import requests
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

EIA_KEY = os.environ.get("EIA_KEY")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

# Manual (workflow_dispatch) runs set TABLE_PREFIX=test_ so they write to the
# test tables. The daily cron leaves it unset, so the default is always prod.
TABLE_PREFIX = os.environ.get("TABLE_PREFIX", "")


def fetch_prices(start, end, series):
    r = requests.get(
        "https://api.eia.gov/v2/petroleum/pri/spt/data/",
        params={
            "api_key": os.environ["EIA_KEY"],
            "frequency": "daily",
            "data[0]": "value",
            "facets[series][]": series,
            "start": start,
            "end": end,
            "sort[0][column]": "period",
            "sort[0][direction]": "asc",
            "length": 5000,
        },
        timeout=30,
)

    r.raise_for_status()
    rows = r.json()["response"]["data"]
    return rows


# def _do_upload(client, regular_rows, premium_rows):
#     client.table(TABLE_REGULAR).insert(regular_rows).execute()
#     client.table(TABLE_PREMIUM).insert(premium_rows).execute()


def upload(regular_rows, premium_rows, timeout=120, retry_delay=5):
    client = create_client(SUPABASE_URL, SUPABASE_KEY)
    deadline = time.monotonic() + timeout
    last_error = None
    attempt = 0

    while time.monotonic() < deadline:
        attempt += 1
        try:
            _do_upload(client, regular_rows, premium_rows)
            return None
        except Exception as e:
            last_error = e
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            wait = min(retry_delay, remaining)
            print(f"Upload attempt {attempt} failed: {e}. Retrying in {wait:.1f}s...")
            time.sleep(wait)

    return last_error


if __name__ == "__main__":
    print("Regular:")
    print(f"  {fetch_prices('2026-01-01', '2026-09-14', 'RBRTE')[-10:]}")
    # for r in regular_rows:
    #     print(f"  {r}")
    # print("Premium:")
    # for r in premium_rows:
    #     print(f"  {r}")
    # error = upload(regular_rows, premium_rows)
    # if error:
    #     print(f"Upload failed after 2 minutes: {error}")
    # else:
    #     print("Uploaded successfully.")
