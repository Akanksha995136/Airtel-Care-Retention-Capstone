import sqlite3
from common import pd, Path, table

db = Path("data/care.db")
db.unlink(missing_ok=True)
con = sqlite3.connect(db)
con.execute("PRAGMA foreign_keys=ON")
con.executescript(Path("schema.sql").read_text())
names = ["plans", "subscribers", "agents", "tickets", "monthly_usage"]
for name in names:
    folder = "data/" if name in ("plans", "agents") else "data/clean/"
    d = pd.read_csv(folder + name + ".csv", dtype={"phone": str})
    if name == "subscribers":
        d = d.iloc[:, :14].copy()
        d.autopay = d.autopay.map({"Yes": 1, "No": 0})
    d.to_sql(name, con, if_exists="append", index=False)
con.row_factory = sqlite3.Row


def probe(entity, test, **changes):
    row = dict(
        con.execute("select * from " + entity + " order by 1 limit 1").fetchone()
    )
    if entity == "subscribers":
        row.update(subscriber_id="TEST", phone="TEST")
        del row["country"], row["support_calls_30d"]
    row.update(changes)
    try:
        con.execute(
            f"insert into {entity} ({','.join(row)}) values ({','.join(['?']*len(row))})",
            tuple(row.values()),
        )
        country, calls = con.execute(
            "select country,support_calls_30d from subscribers where subscriber_id='TEST'"
        ).fetchone()
        return test, False, f"country={country};support_calls_30d={calls}"
    except sqlite3.IntegrityError as e:
        return test, True, str(e)
    finally:
        con.rollback()


phone = con.execute("select phone from subscribers limit 1").fetchone()[0]
table(
    "constraint_tests",
    "test raised message",
    [
        probe("subscribers", "fk_unknown_plan", plan_id="P99"),
        probe("subscribers", "pk_duplicate", subscriber_id="S0001"),
        probe("subscribers", "unique_phone", phone=phone),
        probe("subscribers", "not_null_name", **{"name": None}),
        probe(
            "tickets", "fk_unknown_subscriber", ticket_id="TEST", subscriber_id="S9999"
        ),
        probe("subscribers", "defaults"),
    ],
)
table(
    "db_counts",
    "table rows",
    [(n, con.execute("select count(*) from " + n).fetchone()[0]) for n in names],
)
