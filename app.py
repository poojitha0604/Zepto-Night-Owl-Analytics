"""Zepto Night Owl dashboard. Run locally with: streamlit run app.py"""
import pandas as pd
import plotly.express as px
import streamlit as st

LAUNCH = pd.Timestamp("2026-09-28")
PINK, LIGHT = "#ff2e93", "#f9c6dc"
BANDS = ["Night 0–4h", "4–10h", "10–16h", "16–22h", "22–24h"]

st.set_page_config(page_title="Zepto Night Owl Analytics", page_icon="🦉", layout="wide")


@st.cache_resource(show_spinner="Loading orders…")
def load():
    m = pd.read_csv(
        "Download_Main_Dashboard_Dataset.csv.csv",
        usecols=["order_id", "customer_id", "store_id", "city_clean", "gmv", "order_date_ist",
                 "order_hour_ist", "daypart", "delivered_minutes", "on_time", "experiment_group",
                 "rider_cost_per_order", "contribution_before_store_inr"],
        parse_dates=["order_date_ist"],
    )
    r = pd.read_csv("Download_Refund_Dataset.csv.csv", usecols=["original_order_id", "gmv"])
    s = pd.read_csv("Download_Night_Store_Cost_Dataset.csv.csv", parse_dates=["order_date_ist"])
    # A refund is dated to its original order.
    refunds = r.groupby("original_order_id")["gmv"].sum()
    m["refund"] = -m["order_id"].map(refunds).fillna(0)
    m["week"] = m["order_date_ist"] - pd.to_timedelta(m["order_date_ist"].dt.weekday, unit="D")
    m["band"] = pd.cut(m["order_hour_ist"], [0, 4, 10, 16, 22, 24], right=False, labels=BANDS)
    m["customer_id"] = pd.factorize(m["customer_id"])[0]
    for c in ["store_id", "city_clean", "daypart", "experiment_group"]:
        m[c] = m[c].astype("category")
    m = m.drop(columns="order_id")
    s["city"] = s["store_id"].map(m.drop_duplicates("store_id").set_index("store_id")["city_clean"].astype(str))
    return m, s


orders, store_cost = load()


def money(v):
    if pd.isna(v):
        return "—"
    sign, v = ("-" if v < 0 else ""), abs(v)
    if v >= 1e6:
        return f"{sign}₹{v / 1e6:.1f}M"
    if v >= 1e4:
        return f"{sign}₹{v / 1e3:.0f}K"
    return f"{sign}₹{v:,.2f}"


def pct(a, b):
    return f"{a / b:.1%}" if b else "—"


def cards(items):
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value, border=True)


def show(fig, title, x="", y=""):
    fig.update_layout(title=title, xaxis_title=x, yaxis_title=y, height=340, legend_title_text="",
                      margin=dict(l=10, r=10, t=50, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.25))
    if fig.data and fig.data[0].type == "bar" and fig.data[0].orientation != "h" and isinstance(fig.data[0].x[0], str):
        fig.update_xaxes(type="category")
    st.plotly_chart(fig, config={"displayModeBar": False})


def bar(df, x, y, title, **kw):
    if df.empty:
        st.caption(f"{title}: no data for these filters.")
        return
    kw.setdefault("color_discrete_sequence", [PINK, LIGHT])
    show(px.bar(df, x=x, y=y, **kw), title)


def line(df, x, y, title, **kw):
    if df.empty:
        st.caption(f"{title}: no data for these filters.")
        return
    kw.setdefault("color_discrete_sequence", [PINK, LIGHT])
    show(px.line(df, x=x, y=y, markers=True, **kw), title)


# ---------- filters ----------
st.title("🦉 Zepto Night Owl Analytics")
st.caption("Night = 00:00–04:00 IST · Night delivery launched 28 September 2026")

weeks = sorted(orders["week"].unique())
label = lambda w: pd.Timestamp(w).strftime("%d %b")
with st.expander("Filters", expanded=False):
    f1, f2, f3 = st.columns(3)
    city = f1.selectbox("City", ["All"] + sorted(orders["city_clean"].cat.categories))
    band = f2.selectbox("Hour band", ["All"] + BANDS)
    group = f3.selectbox("Experiment group", ["All", "control", "free_delivery"])
    first, last = st.select_slider("Weeks (week starting)", options=weeks,
                                   value=(weeks[0], weeks[-1]), format_func=label)

mask = orders["week"].between(first, last)
if city != "All":
    mask &= orders["city_clean"] == city
base = mask.copy()  # city and weeks only
if band != "All":
    mask &= orders["band"] == band
if group != "All":
    mask &= orders["experiment_group"] == group
df = orders[mask]
if df.empty:
    st.warning("No orders match these filters.")
    st.stop()

since = df[df["week"] >= LAUNCH]
night, day = since[since["daypart"] == "Night"], since[since["daypart"] == "Day"]

cost = store_cost[(store_cost["order_date_ist"] - pd.to_timedelta(store_cost["order_date_ist"].dt.weekday, unit="D")).between(first, last)]
if city != "All":
    cost = cost[cost["city"] == city]
# Store cost is per store-night, so it cannot be split by experiment group.
can_night = group == "All" and len(night) > 0
night_margin = night["contribution_before_store_inr"].sum() - cost["store_night_cost_inr"].sum() if can_night else float("nan")

tabs = st.tabs(["Overview", "Orders & Revenue", "Night Profitability", "Customers", "A/B Test"])

with tabs[0]:
    cards([("Delivered orders", f"{len(df):,}"), ("Net GMV", money(df["gmv"].sum() - df["refund"].sum())),
           ("Customers", f"{df['customer_id'].nunique():,}"), ("AOV", money(df["gmv"].mean())),
           ("On-time", pct(df["on_time"].sum(), len(df)))])
    a, b = st.columns(2)
    with a:
        w = df.assign(net=df["gmv"] - df["refund"]).groupby("week", as_index=False)["net"].sum()
        bar(w, "week", "net", "Weekly net GMV (₹)")
    with b:
        c = df.assign(net=df["gmv"] - df["refund"]).groupby("city_clean", observed=True, as_index=False)["net"].sum()
        bar(c.sort_values("net"), "net", "city_clean", "Net GMV by city (₹)")
    a, b = st.columns(2)
    with a:
        bar(df.groupby("order_hour_ist", as_index=False).size(), "order_hour_ist", "size", "Orders by hour (IST)")
    with b:
        st.metric("Night share of orders since launch", pct(len(night), len(since)), border=True)
        st.info("**CFO view · full dataset**\n\nNight loses ₹6.32 lakh after store costs (-₹21.52 per order). "
                "All four cities are negative. Free delivery lifts night orders 14.3%.")

with tabs[1]:
    cards([("Total GMV", money(df["gmv"].sum())), ("Refunded GMV", money(df["refund"].sum())),
           ("Refund rate (of GMV)", f"{df['refund'].sum() / df['gmv'].sum():.2%}"),
           ("Avg delivery minutes", f"{df['delivered_minutes'].mean():.1f}")])
    p = since.groupby("daypart", observed=True).agg(gmv=("gmv", "sum"), refund=("refund", "sum"), aov=("gmv", "mean"),
                                                    on_time=("on_time", "mean")).reset_index()
    p["refund_rate"] = p["refund"] / p["gmv"] * 100
    p["on_time"] *= 100
    line(df.groupby("week", as_index=False).size(), "week", "size", "Weekly delivered orders")
    for col, (field, title) in zip(st.columns(3), [("aov", "AOV since launch (₹)"),
                                                    ("refund_rate", "Refund rate since launch (% of GMV)"),
                                                    ("on_time", "On-time since launch (%)")]):
        with col:
            bar(p, "daypart", field, title, text_auto=".2f")
    st.caption("The night delivery promise is 15 minutes; the day promise is 10 minutes.")

with tabs[2]:
    cards([("Night margin after store cost", money(night_margin)),
           ("Per night order", money(night_margin / len(night)) if can_night else "—"),
           ("Day margin before store cost", money(day["contribution_before_store_inr"].sum()) if len(day) else "—"),
           ("Night store cost", money(cost["store_night_cost_inr"].sum()))])
    if group != "All":
        st.caption("Night margin is blank because store cost cannot be split by experiment group.")
    bands = since.groupby("band", observed=True).agg(orders=("gmv", "size"), total=("contribution_before_store_inr", "sum")).reset_index()
    if group == "All":
        bands.loc[bands["band"] == BANDS[0], "total"] -= cost["store_night_cost_inr"].sum()
    else:
        bands = bands[bands["band"] != BANDS[0]]
    bands["per_order"] = bands["total"] / bands["orders"]
    by_city = night.groupby("city_clean", observed=True).agg(orders=("gmv", "size"), before=("contribution_before_store_inr", "sum"))
    by_city.index = by_city.index.astype(str)
    by_city["store_cost"] = cost.groupby("city")["store_night_cost_inr"].sum()
    by_city["per_order"] = (by_city["before"] - by_city["store_cost"]) / by_city["orders"]
    a, b = st.columns(2)
    with a:
        bar(bands, "band", "per_order", "Margin per order by hour band (₹; only night includes store cost)", text_auto=".2f")
    with b:
        if can_night:
            bar(by_city.reset_index().sort_values("per_order"), "city_clean", "per_order", "Night margin per order by city (₹)", text_auto=".2f")
    if can_night:
        wk = night.groupby("week")["contribution_before_store_inr"].sum()
        wc = cost.groupby(cost["order_date_ist"] - pd.to_timedelta(cost["order_date_ist"].dt.weekday, unit="D"))["store_night_cost_inr"].sum()
        line((wk - wc.reindex(wk.index)).rename("margin").reset_index(), "week", "margin", "Weekly night margin (₹)")
        st.subheader("Drill down: city → store")
        pick = st.selectbox("Show stores in", by_city.index.tolist())
        t = night[night["city_clean"] == pick].groupby("store_id", observed=True).agg(
            orders=("gmv", "size"), before=("contribution_before_store_inr", "sum"))
        t.index = t.index.astype(str)
        t["store_cost"] = cost.groupby("store_id")["store_night_cost_inr"].sum()
        t["margin"] = t["before"] - t["store_cost"]
        t["per_order"] = t["margin"] / t["orders"]
        st.dataframe(t.sort_values("per_order").round(2))

with tabs[3]:
    n = night.groupby("customer_id", observed=True).size()
    cards([("Customers", f"{df['customer_id'].nunique():,}"), ("Night customers", f"{len(n):,}"),
           ("Night repeat customers", f"{(n >= 2).sum():,}"), ("Night repeat rate", pct((n >= 2).sum(), len(n)))])
    a, b = st.columns(2)
    with a:
        wk = pd.DataFrame({"All": df.groupby("week")["customer_id"].nunique(),
                           "Night": night.groupby("week")["customer_id"].nunique()}).reset_index()
        line(wk, "week", ["All", "Night"], "Weekly active customers")
    with b:
        per = n.reindex(df["customer_id"].unique(), fill_value=0)
        buckets = pd.cut(per, [-1, 0, 1, 3, 6, 10**9], labels=["0", "1", "2-3", "4-6", "7+"]).value_counts(sort=False)
        bar(buckets.rename_axis("night orders").reset_index(name="customers"), "night orders", "customers", "Customers by night orders")
    st.caption("Repeat = 2 or more delivered night orders. Eight weeks of night data is not proof of retention.")

with tabs[4]:
    # Assigned users = customers seen in the order data for the selected city (all weeks).
    pool = orders if city == "All" else orders[orders["city_clean"] == city]
    assigned = pool.groupby("experiment_group", observed=True)["customer_id"].nunique()
    exp = orders[base & (orders["week"] >= LAUNCH) & (orders["daypart"] == "Night")]
    counts = exp.groupby("experiment_group", observed=True).size().reindex(assigned.index, fill_value=0)
    rate = counts / assigned
    cards([("Free delivery users", f"{assigned['free_delivery']:,}"), ("Control users", f"{assigned['control']:,}"),
           ("Free: night orders per user", f"{rate['free_delivery']:.3f}"), ("Control: night orders per user", f"{rate['control']:.3f}"),
           ("Lift", f"{rate['free_delivery'] / rate['control'] - 1:.1%}" if rate["control"] else "—")])
    weekly = exp.groupby(["week", "experiment_group"], observed=True).size().rename("n").reset_index()
    weekly["experiment_group"] = weekly["experiment_group"].astype(str)
    weekly["rate"] = weekly["n"] / weekly["experiment_group"].map(dict(zip(assigned.index.astype(str), assigned)))
    a, b = st.columns(2)
    with a:
        line(weekly, "week", "rate", "Weekly night orders per assigned user", color="experiment_group")
    with b:
        bar(rate.rename("rate").reset_index(), "experiment_group", "rate", "Night orders per assigned user", text_auto=".3f")
    st.info("Full data: lift 14.3% (approx. 95% CI 9.8% to 18.9%). This tests the fee waiver, not the launch of night delivery.")
    st.caption("The hour band and experiment group filters do not apply to this tab. "
               "Assigned users are customers present in the order data.")
