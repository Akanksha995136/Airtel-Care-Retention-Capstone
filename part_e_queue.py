from common import pd, out, save

sid = "subscriber_id"
d = (
    pd.read_csv(out / "extraction_results.csv")
    .query("status=='accepted'")
    .merge(pd.read_csv("data/clean/tickets.csv"), on="ticket_id", validate="1:1")
    .merge(pd.read_csv(out / "churn_scores.csv"), on=sid, validate="m:1")
)
d["urg"] = d.urgency.map(dict(urgent=0, normal=1, low=2))
d["risk"] = d.risk_band.map(dict(High=0, Medium=1, Low=2))
y = pd.read_csv(out / "subscriber_features.csv").set_index(sid).churned
stats = dict(base_churn_rate=y.mean())
for name, order in [("urgency_only", ["urg"]), ("risk_aware", ["urg", "risk"])]:
    q = d.sort_values(order + ["created_at", "ticket_id"]).head(25)
    ids = q[sid].unique()
    stats[name + "_distinct_subscribers"] = len(ids)
    stats[name + "_churn_rate"] = y.loc[ids].mean()
    if name == "urgency_only":
        stats["urgency_only_low_band_tickets"] = (q.risk_band == "Low").sum()
stats["risk_aware_lift"] = stats["risk_aware_churn_rate"] / stats["base_churn_rate"]
save("queue_evaluation", stats)
q[
    "ticket_id subscriber_id urgency issue_type risk_band churn_probability".split()
].to_csv(out / "priority_queue.csv", index=False)
