from charts import chart_city_bar, chart_resolution_hist, chart_corr_heatmap
import matplotlib.pyplot as plt
import pandas as pd
import pytest


@pytest.mark.parametrize(
    "fn", [chart_city_bar, chart_resolution_hist, chart_corr_heatmap]
)
def test_chart(fn):
    fig = fn(
        pd.read_csv(
            "outputs/subscriber_features.csv"
            if fn == chart_corr_heatmap
            else "data/clean/tickets.csv"
        )
    )
    try:
        ax = fig.axes[0]
        assert any(ch.isdigit() for ch in ax.get_title())
        if fn == chart_city_bar:
            assert (
                ax.get_ylim()[0] == 0
                and ax.get_legend() is None
                and len(ax.patches) == 4
            )
        if fn == chart_resolution_hist:
            assert len(ax.patches) > 5
        if fn == chart_corr_heatmap:
            assert len(ax.images) == 1
    finally:
        plt.close(fig)
