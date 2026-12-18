import os, time, requests
from mock_api import MockTicketAPI
from common import save


def check(r):
    if r.status_code not in (200, 429):
        raise RuntimeError(r.status_code)
    return r


def fetch_all(api, per_page=50, sleep=time.sleep):
    headers = {
        "Authorization": "Bearer " + os.environ.get("CARE_API_TOKEN", "demo-key")
    }
    rows = {}
    s = dict(
        raw_rows_fetched=0,
        api_calls=0,
        pages_with_data=0,
        rate_limited_429=0,
        timeouts=0,
        simulated_wait_seconds=0,
    )
    while True:
        for i in range(5):
            delay = 2**i
            s["api_calls"] += 1
            try:
                r = check(
                    api.get(
                        page=s["pages_with_data"] + 1,
                        per_page=per_page,
                        headers=headers,
                    )
                )
                if r.status_code == 200:
                    break
                s["rate_limited_429"] += 1
                delay = int(r.headers.get("Retry-After", delay))
            except requests.exceptions.Timeout:
                s["timeouts"] += 1
            if i == 4:
                raise RuntimeError("Five failed attempts")
            sleep(delay)
            s["simulated_wait_seconds"] += delay
        batch = r.json()
        if not batch:
            break
        s["pages_with_data"] += 1
        s["raw_rows_fetched"] += len(batch)
        for row in batch:
            rows.setdefault(row["ticket_id"], row)
    s.update(
        unique_tickets=len(rows), duplicates_removed=s["raw_rows_fetched"] - len(rows)
    )
    return list(rows.values()), s


if __name__ == "__main__":
    _, stats = fetch_all(MockTicketAPI(), sleep=lambda s: None)
    probe = MockTicketAPI()
    try:
        check(probe.get())
    except RuntimeError as e:
        stats.update(
            auth_failure_status=e.args[0], auth_failure_retried=probe.calls > 1
        )
    save("ingest_report", stats)
