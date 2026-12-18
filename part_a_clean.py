import hashlib, random
from collections import Counter
from common import pd, out, save, table, Path
from schema_check import missing, validate_record, SCHEMA
from part_a_ingest import fetch_all, MockTicketAPI

dest = Path("data/clean")
dest.mkdir(exist_ok=True)
sid = "subscriber_id"
t, c, k = "tenure_months monthly_charges_inr support_calls_30d".split()
plans = pd.read_csv("data/plans.csv").plan_id


def validate(df, stage):
    errors = [validate_record(r, SCHEMA) for r in df.astype(str).to_dict("records")]
    counts = Counter(pair for row in errors for pair in row)
    return [(stage, *pair, n) for pair, n in sorted(counts.items())] + [
        (stage, "ALL", "rows_with_any_violation", sum(map(bool, errors)))
    ]


def audit(d):
    a = pd.to_numeric(d[t], errors="coerce")
    b = pd.to_numeric(d[c], errors="coerce")
    p = d.plan_id
    checks = dict(
        rows=len(d),
        exact_duplicate_rows=d.duplicated().sum(),
        key_duplicate_rows_after_exact=d.drop_duplicates().duplicated(sid).sum(),
    )
    for col in [t, c, k, "plan_id"]:
        checks["missing_" + col] = d[col].map(missing).sum()
    checks.update(
        contract_distinct_raw=d.contract.nunique(),
        city_distinct_raw=d.city.nunique(),
        tenure_out_of_range=(a.notna() & ~a.between(1, 72)).sum(),
        monthly_charges_not_positive=(b <= 0).sum(),
        billing_total_mismatch=(
            a.between(1, 72) & (b > 0) & (a * b != pd.to_numeric(d.total_billed_inr))
        ).sum(),
        unparseable_signup_date=pd.to_datetime(d.signup_date, errors="coerce")
        .isna()
        .sum(),
        unknown_plan_id=(~p.map(missing) & ~p.isin(plans)).sum(),
    )
    table("audit_report", "check value", checks.items())


def normalize(raw):
    d = raw.apply(lambda x: x.str.strip().str.replace(r"\s+", " ", regex=True))
    for col in d:
        if col != "cancellation_reason":
            d[col] = d[col].mask(d[col].map(missing))
    for col in ["name", "city"]:
        d[col] = d[col].str.title()
    d.phone = d.phone.str.replace(r"\D", "", regex=True).str[-10:]
    d.contract = (
        d.contract.str.lower()
        .str.replace(" ", "-")
        .replace("mnth-to-month", "month-to-month")
    )
    return d


def clean():
    raw = pd.read_csv("data/raw_subscribers.csv", dtype=str, keep_default_na=False)
    audit(raw)
    d = normalize(raw).drop_duplicates()
    log = dict(
        exact_duplicates_dropped=len(raw) - len(d),
        stale_key_duplicates_dropped=d.duplicated(sid).sum(),
    )
    d = d.sort_values("last_updated", kind="stable").drop_duplicates(sid, keep="last")
    ok = d.plan_id.isin(plans)
    rejects = [
        (
            "subscriber",
            r.subscriber_id,
            "missing_plan_id" if pd.isna(r.plan_id) else "unknown_plan_id",
        )
        for r in d[~ok].itertuples()
    ]
    log["rejected_subscribers"] = len(rejects)
    d = d[ok].copy()
    for col in [t, c, k, "total_billed_inr", "retention_offer_declined", "churned"]:
        d[col] = pd.to_numeric(d[col], errors="coerce")
    d.loc[~d[t].between(1, 72), t] = None
    d.loc[d[c] <= 0, c] = None
    for col in [t, c, k]:
        d[col + "_imputed"] = d[col].isna()
        log["imputed_" + col] = d[col].isna().sum()
        d[col] = d[col].fillna(
            d.groupby("plan_id")[col].transform("median")
            if col == c
            else d[col].median()
        )
        if col != c:
            d[col] = d[col].astype(int)
    d.signup_date = pd.to_datetime(d.signup_date, errors="coerce").dt.strftime(
        "%Y-%m-%d"
    )
    d["billing_mismatch"] = (
        ~d[t + "_imputed"] & ~d[c + "_imputed"] & (d.total_billed_inr != d[t] * d[c])
    )
    d["signup_date_invalid"] = d.signup_date.isna()
    d = (
        d.drop(columns=["last_updated", "total_billed_inr"])
        .sort_values(sid)
        .reset_index(drop=True)
    )
    d.to_csv(dest / "subscribers.csv", index=False)
    table(
        "validation_report",
        "stage field rule violations",
        validate(raw, "raw") + validate(d, "clean"),
    )
    log.update(
        billing_mismatch_flagged=d.billing_mismatch.sum(),
        signup_date_invalid_flagged=d.signup_date_invalid.sum(),
        subscribers_out=len(d),
    )
    tickets = pd.DataFrame(
        fetch_all(MockTicketAPI(), sleep=lambda s: None)[0]
    ).sort_values("ticket_id")
    tickets.created_at = pd.to_datetime(tickets.created_at)
    for entity, df, label in [
        ("ticket", tickets, "tickets"),
        ("monthly_usage", pd.read_csv("data/monthly_usage.csv"), "usage_rows"),
    ]:
        keep = df[sid].isin(d[sid])
        for r in df[~keep].itertuples():
            rejects.append(
                (
                    entity,
                    (
                        r.ticket_id
                        if entity == "ticket"
                        else r.subscriber_id + "|" + r.month
                    ),
                    "orphan_subscriber",
                )
            )
        log[label + "_out"] = keep.sum()
        log["rejected_" + label] = (~keep).sum()
        df[keep].to_csv(
            dest / ("tickets.csv" if entity == "ticket" else "monthly_usage.csv"),
            index=False,
        )
    table("rejected_rows", "entity record_id reason", rejects)
    return d, log, hashlib.sha256((dest / "subscribers.csv").read_bytes()).hexdigest()


if __name__ == "__main__":
    _, _, h = clean()
    d, log, h2 = clean()
    assert h == h2
    save("clean_log", dict(log, sha256_run1=h, sha256_run2=h2))
    x = d[~d[c + "_imputed"]].reset_index(drop=True)
    test = x.iloc[random.Random(7).sample(range(len(x)), 200)]
    train = x.drop(test.index)
    table(
        "imputation_experiment",
        "strategy mae_inr",
        [
            (name, (test[c] - v).abs().mean())
            for name, v in zip(
                ["global_mean", "global_median", "plan_median"],
                [
                    train[c].mean(),
                    train[c].median(),
                    test.plan_id.map(train.groupby("plan_id")[c].median()),
                ],
            )
        ],
    )
