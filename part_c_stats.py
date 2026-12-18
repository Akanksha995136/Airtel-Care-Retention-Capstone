import numpy as np
from scipy import stats
from common import pd, table, save

d = pd.read_csv("data/clean/tickets.csv", parse_dates=["created_at"]).dropna(
    subset=["resolution_hours"]
)
x = d.resolution_hours
n = len(x)
mu = x.mean()
sd = x.std(ddof=0)
q1, q3 = x.quantile([0.25, 0.75])
table(
    "descriptives",
    "metric value",
    dict(
        n=n,
        mean=mu,
        median=x.median(),
        std_sample=x.std(),
        std_population=sd,
        skew=x.skew(),
        q1=q1,
        q3=q3,
    ).items(),
)
table(
    "outliers",
    "method parameter count",
    [("IQR", k, (x > q3 + k * (q3 - q1)).sum()) for k in [1.0, 1.5, 3.0]]
    + [("z-score", 3, ((x - mu).abs() > 3 * sd).sum())],
)
samples = dict(
    srs=d.sample(400, random_state=7),
    stratified=d.groupby("city", group_keys=False).sample(frac=400 / n, random_state=7),
    convenience=d.sort_values(["city", "ticket_id"]).head(400),
)


def shares(df):
    return df.city.value_counts(normalize=True)


table(
    "sampling",
    "method n mean_error city_tvd",
    [
        (
            name,
            len(s),
            abs(s.resolution_hours.mean() - mu),
            shares(s).sub(shares(d), fill_value=0).abs().sum() / 2,
        )
        for name, s in samples.items()
    ],
)
rng = np.random.default_rng(42)
means = pd.Series(
    [rng.choice(x.values, size=50, replace=True).mean() for _ in range(500)]
)
se = sd / np.sqrt(50)
save(
    "clt",
    dict(
        empirical_sd_of_means=means.std(),
        theoretical_se=se,
        ratio=means.std() / se,
        skew_of_means=means.skew(),
        skew_of_population=x.skew(),
    ),
)
tests = []


def record(desc, z, df, p=None):
    if p is None:
        p = 2 * stats.t.sf(abs(z), df)
    tests.append(
        (
            "T" + str(len(tests) + 1),
            desc,
            z,
            df,
            p,
            "reject_H0" if p < 0.05 else "fail_to_reject_H0",
        )
    )


def one(a, null):
    return (np.mean(a) - null) * np.sqrt(len(a)) / np.std(a, ddof=1)


record("Resolution vs 24 hours", one(x, 24), n - 1)
weekday = d.created_at.dt.weekday < 5
a, b = x[weekday], x[~weekday]
record(
    "Weekday vs weekend",
    (np.mean(a) - np.mean(b))
    / np.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b)),
    n - 2,
)
agents = pd.read_csv("data/agents.csv")
record(
    "Agent before minus after",
    one(agents.hours_before - agents.hours_after, 0),
    len(agents) - 1,
)
metro = d[d.city.isin(["Bengaluru", "Delhi", "Hyderabad", "Mumbai"])]
groups = metro.groupby("city").resolution_hours
f, p = stats.f_oneway(*(g for _, g in groups))
record("Metro means", f, len(groups) - 1, p)
chi, p, df, _ = stats.chi2_contingency(pd.crosstab(metro.city, metro.channel))
record("Metro and channel", chi, df, p)
table("hypothesis_tests", "test_id description statistic df p_value decision", tests)
ci = []
for city, g in groups:
    width = stats.t.ppf(0.975, len(g) - 1) * g.std() / np.sqrt(len(g))
    ci.append((city, len(g), g.mean(), g.mean() - width, g.mean() + width))
table("confidence_intervals", "city n mean ci_low ci_high", ci)
rates = []
for size in [40, 160]:
    for target in [24, 28]:
        draws = np.random.default_rng(11).choice(
            x.values - mu + target, size=(2000, size), replace=True
        )
        z = (draws.mean(axis=1) - 24) * np.sqrt(size) / draws.std(axis=1, ddof=1)
        rates.append((target, size, np.mean(abs(z) > stats.t.ppf(0.975, size - 1))))
table("error_rates", "true_mean sample_size rejection_rate", rates)
