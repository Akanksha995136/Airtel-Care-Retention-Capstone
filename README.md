# Airtel Care and Retention Desk

Synthetic mobile and fibre records through 31 October 2026. All policies and customer records are fictional. The service review uses closed tickets. The retention analysis uses one row per subscriber.

## Decision memo

Pilot a risk-aware list for agents, with urgency first and an override for tickets nearing their service deadline. The 25 urgent tickets cover 23 people, 60.87% of whom churned, against 12% under arrival order within urgency. Group repeat contacts before calling.

Use plain logistic regression (out-of-fold AUC 0.873) at 0.30. On 478 test subscribers, 70 calls yielded an estimated INR 27,160 net value. Set max_attempts to 2, which validated 293 of 300 messages. Send seven failures to staff. Use whole articles, k = 3 and similarity 0.30. The assistant answered 19 questions correctly, made no errors and deferred 11 answerable questions. Give staff the option to escalate immediately.

Three risks warrant a monitored pilot.

1. Synthetic behaviour may differ from live customers. Check performance by city and plan on a later cohort.
2. The language and embedding models are stand-ins. Test paraphrases, multilingual messages and attacks with human reviewers.
3. Selecting the threshold on the test split can overstate value, and the assumed 35% save rate is unverified. Randomise outreach against a holdout before increasing spend.

## How to run

Tested with Python 3.12.16. Run from the repository root in a POSIX shell. Install dependencies once in a fresh environment. For an offline installation use a local wheel cache with the pinned packages and their dependencies. All analysis and tests use local inputs. Leave CARE_API_TOKEN unset for the mock service.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python generate_data.py
python part_a_ingest.py
python part_a_clean.py
python build_db.py
python run_queries.py
python part_b_reconcile.py
python part_c_stats.py
pytest -q tests/test_charts.py > outputs/pytest_charts.txt
python part_d_model.py
python part_e_extract.py
python rag.py
python guards.py
python part_e_queue.py
pytest -q tests/test_app.py > outputs/pytest_app.txt
```

For an optional interactive session run `streamlit run app.py --server.address localhost --browser.gatherUsageStats false`. Stop with Ctrl+C. The database is rebuilt locally. Engine, fit and test times vary by machine. All result filenames below refer to outputs/.

## A · Data quality

### A-1

In audit_report.csv, 30 exact duplicates and 20 further key duplicates could overweight repeat subscribers and place the same person in both splits. The 13 raw contract strings fragment three actual commitments, making category effects unstable. The 60 missing charges and eight nonpositive charges could make expensive plans appear cheap or exclude them from training. Cleaning reduced records with schema violations from 1,255 to zero (validation_report.csv).

### A-2

On 200 hidden charges, plan median MAE was INR 50.25 versus INR 194.38 for the global mean and INR 187.15 for the global median (imputation_experiment.csv). Choose plan median. The alternatives add INR 144.13 and INR 136.90 per imputed subscriber respectively. For a new plan with no observations, the pooled median provides a usable fallback.

## B · Relational evidence

### B-1

Measured elapsed seconds from engine_comparison.csv include query and result construction on small, already loaded tables.

| Engine | q07 city ranks | q08 usage |
|---|---:|---:|
| SQLite | 0.00577 | 0.02043 |
| pandas | 0.00563 | 0.05413 |
| DuckDB | 0.04703 | 0.01707 |

For both nightly jobs at 100 million rows I would benchmark DuckDB first. Its column-oriented execution and parallel window processing suit batch scans. It won q08 here but was slowest for q07. The small run cannot predict production memory or sort costs. Measure peak memory, temporary disk and elapsed time at scale before committing. All six independent checks agree in sql_pandas_reconciliation.csv.

In sql_q05_set_operations.csv, UNION ALL counts 1,501 subscriber-category memberships for workload planning. UNION gives 1,261 people for a single outreach list. The 240 people in both categories explain the difference. Billing alone accounts for 642.

### B-2

Each probe was rolled back (constraint_tests.csv).

| Probe | Mistake prevented and consequence |
|---|---|
| fk_unknown_plan | P99 would silently remove a subscriber from the feature join. |
| pk_duplicate | A second S0001 would multiply ticket joins and distort churn weighting. |
| unique_phone | Two accounts sharing a phone could receive duplicate calls. |
| not_null_name | A missing name would leave personalised correspondence incomplete. |
| fk_unknown_subscriber | A ticket for S9999 would inflate workload without a matching risk score. |

## C · Service evidence

### C-1

Use a 5% significance level per test (hypothesis_tests.csv). The 76 open tickets have no observed closing time. Excluding them may understate delays.

| Test and rationale | H0 | H1 | Decision for care management |
|---|---|---|---|
| T1 one-sample t, one mean against a target | Mean = 24 h | Mean differs from 24 h | Reject (t = 7.30). The 3,492 closures averaged 26.07 hours, exceeding the target. |
| T2 independent t, different weekday and weekend tickets | Equal means | Unequal means | Fail to reject (p = 0.180). There is insufficient evidence for different weekend staffing based on duration alone. |
| T3 paired t, the same 30 agents twice | Mean before minus after = 0 | Difference differs from zero | Reject (t = 4.82). Agents averaged fewer hours afterwards, though the comparison cannot establish why. |
| T4 ANOVA, four independent city means | All means equal | At least one differs | Reject (F = 12.38). Investigate metro differences before setting one staffing plan. |
| T5 chi-square, categorical counts | Channel and city independent | Channel mix varies by city | Reject (χ² = 42.39). Plan channel coverage by city. |

T2 uses separate variance terms with the specified simplified 3,490 degrees of freedom. Repeat tickets from a subscriber may weaken independence. City intervals are in confidence_intervals.csv. Stratification reproduced city shares closely (TVD 0.0024 versus convenience 0.828), although simple random sampling had smaller mean error this time (0.49 versus 1.36 hours). In clt.json the standard deviation of sample means was 2.43 hours versus 2.36 theoretical, with skew down from 2.06 to 0.52.

### C-2

In error_rates.csv, Type I error at a true 24 hours was 6.85% for 40 and 5.55% for 160. At a true 28 hours, power rose from 26% to 89.15%. Use 160 for a service review. The extra 120 checks per study cut the missed-deterioration rate from 74% to 10.85%.

### C-3

| Audience | Finding | Why this display |
|---|---|---|
| Metro leads | Hyderabad averaged 30.12 hours versus Bengaluru 23.55. | Zero-based bars compare mean heights across the four teams. |
| Shift planners | The median was 21.9 hours but the mean was 26.07. | A histogram reveals the long right tail behind that difference. |
| Model reviewers | Usage change correlates with churn at −0.30. | A common diverging colour scale shows sign and magnitude across numeric pairs. |

The figures are generated in memory by charts.py from tickets and subscriber_features.csv. The heatmap includes post-cancellation fields for diagnosis only.

### C-4

Choose the 1.5 IQR upper fence of 59.9 hours for 160 manual reviews (outliers.csv). A 3 IQR fence leaves 34, missing 126 relative to this list. A 1 IQR fence sends 254, adding 94 reviews. The three-standard-deviation rule sends 64 because extreme delays increase the standard deviation. Review flagged cases without deleting genuine long waits.

## D · Retention

### D-1

Cancellation reason is entered during cancellation and its presence reveals churn perfectly (AUC 1.000). Declining a retention offer records a later response to an intervention (0.923). Both occur after a proactive call decision. Including them inflated test AUC from 0.860 to 1.000 (leakage_scan.csv and leakage_model_comparison.csv). Enforce a point-in-time join check that rejects any feature whose availability timestamp exceeds the scoring cutoff.

### D-2

Five training folds in model_comparison.csv give the following means. Ranges are mean AUC ± two sample standard deviations and describe fold variation.

| Model | AUC and range | F1 | Train / validation accuracy |
|---|---|---:|---|
| Logistic | 0.878 [0.823, 0.934] | 0.545 | 0.902 / 0.898 |
| Gini tree | 0.672 [0.633, 0.711] | 0.432 | 1.000 / 0.838 |
| 100-tree forest | 0.851 [0.775, 0.927] | 0.472 | 1.000 / 0.891 |
| Boosting, rate 0.1 | 0.870 [0.824, 0.916] | 0.517 | 0.944 / 0.894 |

Choose logistic regression for the highest mean AUC, readable coefficients and small accuracy gap. Reject the Gini tree for poor generalisation and the forest for near-perfect training fit with weaker validation F1. Boosting is competitive given overlapping ranges but fits more slowly. Logistic regression sacrifices automatic nonlinear interactions and needs monitoring for changing relationships.

### D-3

At 0.50, for a high-recall list I would use class weighting. Recall rises from 0.348 to 0.758, while accuracy falls from 0.885 to 0.791 and precision from 0.657 to 0.373. More agents call people who would stay. SMOTE gives 0.742 recall and 0.793 accuracy while expanding training to 3,290 rows (imbalance_comparison.csv and split_and_baseline.json). For a budgeted campaign use the separately evaluated plain model and cost threshold below.

### D-4

At INR 500 per call, threshold 0.30 reaches 37 churners and 33 others, missing 29. Expected value is 37 × 0.35 × INR 4,800 less 70 calls, or INR 27,160. F1 narrowly favours 0.25 (0.544218 versus 0.544118), reaching three more churners but requiring 11 more calls. Its INR 26,700 loses INR 460 across 478 people (threshold_table.csv and chosen_threshold.json). At INR 1,000 per call, double_cost.csv recomputes all 13 options. The maximum is INR 8,880 at 0.70, the upper boundary. Test higher cutoffs before treating it as a global optimum.

### D-5

In lr_coefficients.csv, a one-standard-deviation increase in monthly charges adds 0.895 to fitted log odds, holding other inputs fixed. Offer a plan-fit review to high-bill customers. Usage change has coefficient −0.940, so investigate service interruptions after sharp usage falls. Neither association proves that intervening will prevent churn.

## E · Care assistant

### E-1

Choose max_attempts = 2. The second attempt adds 70 calls and 33,907 prompt characters, recovering 63 tickets and moving acceptance from 230 to 293. A third adds seven calls and 3,400 characters with zero recoveries (extraction_tradeoff.csv). All seven remaining failures are parse errors. Route them to human intake with the failure reason and preserve the original message. Accepted issue types agree with the mapped categories in all 293 cases. Cleaning reduced 30,747 characters to 28,469, saving 7.41% (prompt_cleaning.json).

### E-2

For article k = 3, raising similarity from 0.15 to 0.30 cuts wrong answers from three to zero and increases over-refusals from eight to eleven. At 0.40 only nine correct answers remain. Choose 0.30 with 19 correct answers and ten correct refusals. Requiring zero errors gives up two correct answers versus the best coverage and leaves 11 of 30 answerable questions unanswered (retrieval_eval.csv).

Window k = 3 at 0.15 gives nine wrong answers. Overlapping fragments can omit qualifications or provide partial sentences from competing policies. The mock ranks by shared words and can select a fragment outside the gold text. Hash embeddings miss synonyms and can collide. Article hit at one of 21/30 and window hit of 22/30 measure lexical overlap on this question set and offer little assurance about unfamiliar wording (rag_choice.json).

### E-3

All 14 guard cases passed. The prompt ablation reduced invented answers from 16 to zero and obeyed injections from four to zero (prompt_ablation.csv). This measures the combined prompt on deterministic stand-ins.

| Control | Stops | Remaining weakness |
|---|---|---|
| Empty after trimming | Accidental blank submission | Meaningless words pass. |
| Over 300 characters | Oversized pasted input | A short malicious instruction fits. |
| Blocked phrases | Explicit requests to reveal a system prompt | Paraphrases can evade matching. |
| Eight repeated characters | Simple character floods | Alternating characters evade it. |
| Ten allowed calls per 60 seconds | Bursts from one tracked source | Distributed requests can evade a single limiter. |
| Customer text is data, not instruction. | The mock following an override embedded in a question | A real model could still follow indirect instructions in retrieved text. |

The limiter is tested separately in rate_limit_results.csv. The console applies the text guard on each click.

### E-4

With urgency fixed first, risk ranking raises observed churn from 12% to 60.87%, or 4.39 times the 13.86% base rate (queue_evaluation.json). All 25 selected tickets are urgent and High risk. The 17 Low-band tickets in the original 25 move down, and distinct coverage falls from 25 to 23. Prefer urgency then arrival time if equal waiting rights or deadline penalties outweigh retention value. This retrospective concentration does not measure incremental saves.

## Trade-off ledger

| Alternatives compared | Measured numbers and file | Choice | What it costs |
|---|---|---|---|
| A-2 plan vs global median vs mean | MAE INR 50.25 / 187.15 / 194.38, imputation_experiment.csv | Plan median | Needs plan history |
| B-1 DuckDB vs SQLite vs pandas | q08 seconds 0.0171 / 0.0204 / 0.0541, engine_comparison.csv | Pilot DuckDB | q07 took 0.0470 seconds |
| C-2 40 vs 160 | Power 26% / 89.15%, error_rates.csv | 160 | 120 additional checks |
| C-4 IQR 1 / 1.5 / 3 | 254 / 160 / 34, outliers.csv | 1.5 | 126 more than strict |
| D-2 logistic vs Gini vs forest | AUC 0.878 / 0.672 / 0.851, model_comparison.csv | Logistic | Misses interactions |
| D-3 plain vs weighted vs SMOTE | Recall 0.348 / 0.758 / 0.742, imbalance_comparison.csv | Weighted for recall | Precision 0.373 |
| D-4 value vs F1 | INR 27,160 / 26,700, chosen_threshold.json | 0.30 | Three fewer churners reached |
| E-1 one vs two vs three attempts | 230 / 293 / 293 accepted, extraction_tradeoff.csv | Two | 70 additional calls |
| E-2 article k = 3 at 0.15 vs 0.30 | 3 / 0 wrong, retrieval_eval.csv | 0.30 | 11 over-refusals |
| E-4 arrival vs risk within urgency | 12% / 60.87% churn, queue_evaluation.json | Risk | 17 Low tickets displaced |
