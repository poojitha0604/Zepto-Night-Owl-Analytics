"""Experiment readout, break-even scenario and bonus checks for the report.

Unzip the organiser's dataset into raw/, then run from the repo folder:
    pip install duckdb pandas numpy scipy
    python analysis/experiment.py
"""
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

# Reuse the cleaning steps from the SQL file so both give the same numbers.
con = duckdb.connect()
con.execute(open("sql/night_owl.sql", encoding="utf-8").read().split("-- ---------- Data quality counts")[0])
d = con.sql("SELECT customer_id, city, ts_ist, gmv, margin, delivery_fee, part, since_launch FROM delivered").df()
users = pd.read_csv("raw/experiment_assignment.csv").merge(pd.read_csv("raw/customers.csv"), on="customer_id").set_index("customer_id")
d["week"] = (d["ts_ist"].dt.normalize() - pd.Timestamp("2026-09-28")).dt.days // 7 + 1
night = d[d["since_launch"] & (d["part"] == "Night")]
day = d[d["since_launch"] & (d["part"] == "Day")]
pre = d[~d["since_launch"]]

# One row per assigned user, including those who never ordered.
users["orders_before"] = pre.groupby("customer_id").size()
users["night_orders"] = night.groupby("customer_id").size()
users["day_orders"] = day.groupby("customer_id").size()
users["night_margin"] = night.groupby("customer_id")["margin"].sum()
users["day_margin"] = day.groupby("customer_id")["margin"].sum()
users = users.fillna(0)
users["total_margin"] = users["night_margin"] + users["day_margin"]
users["converted"] = (users["night_orders"] > 0).astype(float)
free, control = (users[users["experiment_group"] == g] for g in ("free_delivery", "control"))


def compare(name, x, y):
    """Difference in means and relative lift (delta method on the log ratio), with 95% intervals."""
    vx, vy = x.var() / len(x), y.var() / len(y)
    diff, se = x.mean() - y.mean(), (vx + vy) ** 0.5
    log, log_se = np.log(x.mean() / y.mean()), (vx / x.mean() ** 2 + vy / y.mean() ** 2) ** 0.5
    lift, lo, hi = np.exp([log, log - 1.96 * log_se, log + 1.96 * log_se]) - 1
    print(f"{name:28} free {x.mean():9.4f}  control {y.mean():9.4f}  diff {diff:8.4f} [{diff - 1.96 * se:.4f}, {diff + 1.96 * se:.4f}]"
          f"  lift {lift:6.1%} [{lo:.1%}, {hi:.1%}]  p {2 * stats.norm.sf(abs(diff / se)):.2g}")


print("Was the split fair?")
print(f"  {len(free):,} free, {len(control):,} control, p = {stats.binomtest(len(free), len(users)).pvalue:.2f}")
print(f"  city mix p = {stats.chi2_contingency(pd.crosstab(users['city'], users['experiment_group']))[1]:.2f}")
compare("orders before launch", free["orders_before"], control["orders_before"])

print("\nEffect since launch, per assigned user")
for col in ["night_orders", "converted", "night_margin", "day_orders", "total_margin"]:
    compare(col, free[col], control[col])
compare("orders per night customer", free.loc[free["night_orders"] > 0, "night_orders"], control.loc[control["night_orders"] > 0, "night_orders"])

print("\nAverage night order value (standard error clustered by user)")
parts = []
for grp in (free, control):
    s = night[night["customer_id"].isin(grp.index)].groupby("customer_id")["gmv"].agg(["sum", "size"])
    mean = s["sum"].sum() / s["size"].sum()
    parts.append((mean, ((s["sum"] - mean * s["size"]).var() * len(s)) ** 0.5 / s["size"].sum()))
gap, se = parts[0][0] - parts[1][0], np.hypot(parts[0][1], parts[1][1])
print(f"  free {parts[0][0]:.2f}, control {parts[1][0]:.2f}, diff {gap:.2f} [{gap - 1.96 * se:.2f}, {gap + 1.96 * se:.2f}]")

print("\nNovelty effect: lift by week")
for w in range(1, 9):
    n = night[night["week"] == w].groupby("customer_id").size()
    compare(f"week {w}", n.reindex(free.index, fill_value=0), n.reindex(control.index, fill_value=0))

print("\nIf everyone paid the fee: control margin per user x all users - store cost")
rng, store_cost, boot = np.random.default_rng(1), 4 * 56 * 2300, {}
for city in sorted(users["city"].unique()):
    y, n = control.loc[control["city"] == city, "night_margin"].to_numpy(), (users["city"] == city).sum()
    boot[city] = np.array([rng.choice(y, len(y)).mean() * n - store_cost for _ in range(2000)])
    lo, hi = np.percentile(boot[city], [2.5, 97.5])
    print(f"  {city:10} {y.mean() * n - store_cost:10,.0f} [{lo:,.0f}, {hi:,.0f}]")
lo, hi = np.percentile(boot["Bengaluru"] + boot["Mumbai"], [2.5, 97.5])
print(f"  Bengaluru + Mumbai range [{lo:,.0f}, {hi:,.0f}]")

print("\nBonus: change in day orders per customer, before and after launch")
change = users["day_orders"] - users["orders_before"]
a, b = change[users["converted"] == 1], change[users["converted"] == 0]
gap, se = a.mean() - b.mean(), (a.var() / len(a) + b.var() / len(b)) ** 0.5
print(f"  night customers {a.mean():.3f}, others {b.mean():.3f}, gap {gap:.3f} [{gap - 1.96 * se:.3f}, {gap + 1.96 * se:.3f}]")

weekly = night.groupby("week").size()
print(f"\nBonus: night orders by week {weekly.tolist()}; forecast {weekly.tail(4).mean():,.0f} a week")
