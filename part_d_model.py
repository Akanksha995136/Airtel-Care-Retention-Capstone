import numpy as np
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_validate,
    cross_val_predict,
)
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import (
    roc_auc_score as auc,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)
from imblearn.over_sampling import SMOTE
from common import pd, out, save, table

df = pd.read_csv(out / "subscriber_features.csv").fillna(
    {"tickets_90d": 0, "high_priority_tickets": 0}
)
num = list(df.columns[3:12])
cat = ["line", "contract"]
X = pd.get_dummies(df[num + cat], columns=cat, drop_first=True).astype(float)
y = df.churned
a, b, u, v = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
zeros = np.zeros(len(v))
baseline = dict(
    train_rows=len(a),
    test_rows=len(b),
    train_churners=u.sum(),
    test_churners=v.sum(),
    lazy_accuracy=accuracy_score(v, zeros),
    lazy_recall=recall_score(v, zeros),
)
leaks = df[["retention_offer_declined"]].assign(
    cancellation_reason=df.cancellation_reason.notna().astype(int)
)
scan = []
for col, x in df[num].join(leaks).items():
    score = auc(y, x.fillna(x.median()))
    score = max(score, 1 - score)
    scan.append((col, score, score >= 0.9))
table("leakage_scan", "feature single_feature_auc flagged", scan)


def lr(weight=None):
    return LogisticRegression(max_iter=1000, random_state=42, class_weight=weight)


def pipe(model):
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), model)


comp = []
for variant, x in [("clean", X), ("with_leaks", X.join(leaks))]:
    m = pipe(lr()).fit(x.loc[u.index], u)
    coef = np.sort(abs(m[-1].coef_[0]))
    comp.append(
        (
            variant,
            auc(v, m.predict_proba(x.loc[v.index])[:, 1]),
            coef[-1],
            np.median(coef[:-1]),
        )
    )
table(
    "leakage_model_comparison",
    "variant test_auc largest_abs_coefficient median_abs_other_coefficients",
    comp,
)
cv = StratifiedKFold(5, shuffle=True, random_state=42)
models = dict(lr=lr())
for k in range(3, 12, 2):
    models[f"knn_k{k}"] = KNeighborsClassifier(k)
models["knn_k7_manhattan"] = KNeighborsClassifier(7, p=1)
for criterion in ["entropy", "gini"]:
    models["dt_" + criterion] = DecisionTreeClassifier(
        criterion=criterion, random_state=42
    )
models["dt_entropy_d4"] = DecisionTreeClassifier(
    criterion="entropy", max_depth=4, random_state=42
)
for n in [10, 20, 50, 100]:
    models[f"rf_{n}"] = RandomForestClassifier(n_estimators=n, random_state=42)
for rate in [0.1, 0.5]:
    models[f"gb_lr{rate}"] = GradientBoostingClassifier(
        learning_rate=rate, max_depth=3, n_estimators=100, random_state=42
    )
rows = []
for name, model in models.items():
    s = cross_validate(
        pipe(model),
        a,
        u,
        cv=cv,
        scoring=["f1", "roc_auc", "accuracy"],
        return_train_score=True,
        error_score="raise",
    )
    f = s["test_f1"]
    z = s["test_roc_auc"]
    mu = z.mean()
    sd = z.std(ddof=1)
    rows.append(
        (
            name,
            f.mean(),
            f.std(ddof=1),
            mu,
            sd,
            mu - 2 * sd,
            mu + 2 * sd,
            s["test_accuracy"].mean(),
            s["train_accuracy"].mean(),
            s["fit_time"].mean(),
        )
    )
table(
    "model_comparison",
    "model cv_f1_mean cv_f1_std cv_auc_mean cv_auc_std cv_auc_low cv_auc_high cv_accuracy_mean train_accuracy_mean fit_seconds_mean",
    rows,
)
plain = pipe(lr()).fit(a, u)
prep = plain[:-1]
resampled, labels = SMOTE(random_state=42).fit_resample(prep.transform(a), u)
save(
    "split_and_baseline",
    dict(baseline, smote_train_rows=len(labels), smote_train_churners=labels.sum()),
)
rows = []
for name, m, test in [
    ("none", plain, b),
    ("class_weight_balanced", pipe(lr("balanced")).fit(a, u), b),
    ("smote", lr().fit(resampled, labels), prep.transform(b)),
]:
    pred = m.predict(test)
    rows.append(
        (
            name,
            accuracy_score(v, pred),
            precision_score(v, pred),
            recall_score(v, pred),
            f1_score(v, pred),
            auc(v, m.predict_proba(test)[:, 1]),
        )
    )
table("imbalance_comparison", "strategy accuracy precision recall f1 roc_auc", rows)
prob = plain.predict_proba(b)[:, 1]
rows = []
for i in range(10, 71, 5):
    pred = prob >= i / 100
    tn, fp, fn, tp = confusion_matrix(v, pred).ravel()
    rows.append(
        (
            i / 100,
            tp,
            fp,
            fn,
            precision_score(v, pred),
            recall_score(v, pred),
            f1_score(v, pred),
            round(tp * 0.35 * 4800 - (tp + fp) * 500),
        )
    )
grid = table(
    "threshold_table", "threshold tp fp fn precision recall f1 net_value_inr", rows
)
table(
    "double_cost",
    "threshold net_value_inr",
    zip(grid.threshold, grid.net_value_inr - 500 * (grid.tp + grid.fp)),
)
best = grid.loc[grid.net_value_inr.idxmax()]
f = grid.loc[grid.f1.idxmax()]
T = best.threshold
save(
    "chosen_threshold",
    dict(
        threshold=T,
        net_value_inr=int(best.net_value_inr),
        f1_optimal_threshold=f.threshold,
        net_value_at_f1_optimal_inr=int(f.net_value_inr),
    ),
)
table("lr_coefficients", "feature coefficient", zip(X.columns, plain[-1].coef_[0]))
oof = cross_val_predict(pipe(lr()), X, y, cv=cv, method="predict_proba")[:, 1].round(4)
bands = np.select([oof >= T, oof >= T / 2], ["High", "Medium"], default="Low")
table(
    "churn_scores",
    "subscriber_id churn_probability risk_band",
    zip(df.subscriber_id, oof, bands),
)
g = y.groupby(bands)
save(
    "churn_scores_summary",
    dict(
        oof_roc_auc=auc(y, oof),
        threshold=T,
        rows_per_band=g.size().to_dict(),
        churn_rate_per_band=g.mean().to_dict(),
    ),
)
