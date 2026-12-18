# SQLite rounds halves away from zero, pandas to even. Allow one cent plus float error.
import re, sqlite3, shutil, duckdb
from time import perf_counter
from common import Path, out, pd, table

shutil.copyfile(out / "sql_q09_features.csv", out / "subscriber_features.csv")
con = sqlite3.connect("data/care.db")
con.execute("PRAGMA foreign_keys=ON")
parts = re.split(r"^-- name: (\w+)\s*$", Path("queries.sql").read_text(), flags=re.M)
queries = {k[:3]: v for k, v in zip(parts[1::2], parts[2::2])}
(out / "q01_unpaged_rows.txt").write_text(
    str(len(pd.read_sql(queries["q01"].split("LIMIT")[0], con))) + "\n"
)
subscribers = pd.read_csv("data/clean/subscribers.csv")
monthly_usage = pd.read_csv("data/clean/monthly_usage.csv")
plans = pd.read_csv("data/plans.csv")
tickets = pd.read_csv("data/clean/tickets.csv")
sid = "subscriber_id"
p = "plan_id"
c = "monthly_charges_inr"


def ranking():
    d = subscribers.sort_values(["city", c, sid], ascending=[True, False, True])[
        ["city", sid, c]
    ].copy()
    g = d.groupby("city")
    d["row_num"] = g.cumcount() + 1
    for col, method in [("rnk", "min"), ("dense_rnk", "dense")]:
        d[col] = g[c].rank(method, ascending=False)
    d["city_avg_charges_inr"] = g[c].transform("mean")
    return d[d.row_num <= 3].reset_index(drop=True)


def trend():
    d = monthly_usage.sort_values([sid, "month"]).copy()
    g = d.groupby(sid).data_gb
    d["usage_sep_gb"] = g.shift()
    d["usage_change_pct"] = (100 * (d.data_gb - d.usage_sep_gb) / d.usage_sep_gb).round(
        2
    )
    d["usage_3m_avg_gb"] = g.rolling(3).mean().droplevel(0).round(2)
    return (
        d[d.month == "2026-10"]
        .drop(columns="month")
        .rename(columns={"data_gb": "usage_oct_gb"})
        .reset_index(drop=True)
    )


results = []
timings = []


def check(q, d, engine="pandas"):
    ref = pd.read_csv(next(out.glob("sql_" + q + "_*.csv")))
    pd.testing.assert_frame_equal(
        ref, d, check_dtype=False, check_exact=False, atol=0.01 + 1e-9, rtol=0
    )
    results.append((q, engine, len(ref), len(d), True))


a = (
    plans.merge(subscribers, on=p)
    .groupby(p)
    .agg(
        subscribers=(sid, "size"),
        avg_charges_inr=(c, "mean"),
        churn_rate_pct=("churned", "mean"),
    )
    .reset_index()
)
a.churn_rate_pct *= 100
check("q02", a)
check(
    "q03",
    plans.merge(subscribers, on=p, how="left")
    .groupby([p, "plan_name"])[sid]
    .count()
    .reset_index(name="subscribers"),
)
b, r = [set(tickets[tickets.category == v][sid]) for v in ["billing", "router"]]
check(
    "q05",
    pd.DataFrame(
        [
            dict(
                n_union_all=len(b) + len(r),
                n_union=len(b | r),
                n_intersect=len(b & r),
                n_billing_only=len(b - r),
            )
        ]
    ),
)
for q, fn in [("q07", ranking), ("q08", trend)]:
    for engine, run in [
        ("pandas", fn),
        ("SQLite", lambda: pd.read_sql(queries[q], con)),
        ("DuckDB", lambda: duckdb.sql(queries[q]).df()),
    ]:
        start = perf_counter()
        d = run()
        timings.append((engine, q, perf_counter() - start))
        if engine == "pandas" or (engine == "DuckDB" and q == "q07"):
            check(q, d, engine.lower())
table("sql_pandas_reconciliation", "query engine rows_sql rows_other match", results)
table("engine_comparison", "engine query seconds", timings)
