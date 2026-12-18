import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def chart_city_bar(tickets):
    means = (
        tickets.groupby("city")
        .resolution_hours.mean()
        .loc[["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]]
        .sort_values()
    )
    fig, ax = plt.subplots(layout="constrained")
    ax.bar(means.index, means, color=["#18766a"] * 3 + ["#bb5320"])
    ax.set(
        ylim=(0, None),
        ylabel="Mean hours to close",
        title=f"{means.idxmax()} is slowest at {means.max():.2f} hours",
    )
    return fig


def chart_resolution_hist(tickets):
    x = tickets.resolution_hours.dropna()
    fig, ax = plt.subplots(layout="constrained")
    ax.hist(x, bins=35, color="#18766a", edgecolor="white")
    ax.set(
        xlabel="Hours to close",
        ylabel="Closed tickets",
        title=f"Median {x.median():.1f} hours, mean {x.mean():.2f}",
    )
    return fig


def chart_corr_heatmap(features):
    c = features.corr(numeric_only=True)
    fig, ax = plt.subplots(figsize=(9, 8), layout="constrained")
    im = ax.imshow(c, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(c)), c.columns, rotation=65, ha="right")
    ax.set_yticks(range(len(c)), c.index)
    ax.set_title(
        f"Usage change and churn correlate at {c.loc['usage_change_pct','churned']:.2f}"
    )
    fig.colorbar(im, ax=ax)
    return fig
