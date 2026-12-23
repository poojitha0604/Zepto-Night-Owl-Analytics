"""Zepto Night Owl dashboard. Run locally with: streamlit run app.py"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

LAUNCH = pd.Timestamp("2026-09-28")
PINK, LIGHT = "#ff2e93", "#f9c6dc"
BANDS = ["Night 0–4h", "4–10h", "10–16h", "16–22h", "22–24h"]

st.set_page_config(page_title="Zepto Night Owl Analytics", page_icon="🦉", layout="wide")


@st.cache_resource(show_spinner="Loading orders…")
def load():
    # Cleaned, delivered orders with refunds already attached to the original order.
    m = pd.read_parquet("data/orders.parquet")
    s = pd.read_parquet("data/store_cost.parquet")
    # Every customer assigned to the experiment, including those who never ordered.
    assigned = pd.read_csv("data/assigned_users.csv")
    return m, s, assigned


orders, store_cost, assigned_users = load()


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


CSS = """
<style>
.stApp {background:#32045e}
header[data-testid="stHeader"] {background:transparent}
.block-container {padding:2.5rem 1rem 1rem;max-width:none}
.panel, .kpi, .tbl, [data-testid="stPlotlyChart"], [data-testid="stDataFrame"] {
  background:#240046;border:1px solid #5a1a9e;border-radius:10px;box-shadow:0 0 12px #5a1a9e66}
[data-testid="stPlotlyChart"] {overflow:hidden}
.panel {padding:10px 14px;margin-bottom:.8rem}
.kpis {display:flex;flex-wrap:wrap;gap:8px;margin-bottom:1rem}
.kpi {flex:1 1 150px;padding:6px 10px 10px;text-align:center}
.kpi span {display:block;text-align:left;font-size:13px}
.kpi b {display:block;font-size:31px;line-height:1.35}
.note {background:#f9c6dc;color:#3c096c;border-radius:10px;padding:12px 16px;line-height:1.55;margin-bottom:1rem}
.note h4 {color:#3c096c;margin:0;padding:0 0 4px;font-weight:400}
.rider {background:#240046;border:1px solid #6a1fb5;border-radius:10px;padding:6px;margin-top:8px;box-sizing:border-box}
.rider svg {width:100%;height:auto;display:block}
.brand {text-align:center;line-height:1.25}
.brand b {display:block;color:#ff2e93;font-size:42px;font-weight:400}
.stButton button {background:#240046;border:1px solid #5a1a9e;border-radius:0}
.stButton button[kind="primary"] {background:#ff2e93;border-color:#ff2e93}
.owl svg {width:100%;height:auto;max-width:200px;display:block;margin:auto}
.tbl {padding:8px 10px;overflow:auto;box-sizing:border-box}
.tbl table {width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}
.tbl th {background:#f9c6dc;color:#3c096c;font-weight:400;text-align:right;padding:4px 6px}
.tbl td {text-align:right;padding:4px 6px;border:0}
.tbl th:first-child, .tbl td:first-child {text-align:left}
.tbl tr:nth-child(even) td {background:#6a1fb5}
[class*="st-key-cell"] {flex:none !important;height:330px}
[class*="st-key-cell"] :is(.stElementContainer:has(.stPlotlyChart), .stFullScreenFrame, .stPlotlyChart) {height:100% !important;box-sizing:border-box}
[class*="st-key-cell"]:has(.note, .tbl) {height:auto}
.note, .tbl {margin-bottom:0}
/* Laptops and larger: size everything from the window height so a page never scrolls. */
@media (min-width:1000px) and (min-height:480px) {
  header[data-testid="stHeader"] {display:none}
  .block-container {padding:8px 12px 0}
  [data-testid="stMain"] {overflow:hidden}
  [data-testid="stVerticalBlock"] {gap:8px}
  [data-testid="stHorizontalBlock"] {gap:8px}
  .stMarkdown, .stMarkdown > div, [data-testid="stMarkdownContainer"] {margin-bottom:0 !important}
  .panel, .kpis {margin-bottom:0}
  .title {height:66px;box-sizing:border-box;padding:8px 14px}
  .kpis {flex-wrap:nowrap;height:68px}
  .kpi {padding:4px 10px;flex-basis:0;min-width:0}
  .kpi span {font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .kpi b {font-size:26px;line-height:1.3}
  [class*="st-key-cell"], [class*="st-key-cell"]:has(.note, .tbl) {height:calc((100vh - 182px) / 2)}
  .st-key-cell_drill {height:260px}
  .note, .tbl {height:calc((100vh - 182px) / 2);overflow:auto;box-sizing:border-box;font-size:13px;line-height:1.45}
  .st-key-cell_6:has(button) .note {height:calc((100vh - 182px) / 2 - 42px)}
  .note h4 {font-size:17px}
  .note:has(.rider) {display:flex;flex-direction:column;padding:8px 10px;line-height:1.35}
  .rider {flex:1;min-height:70px;margin-top:6px}
  .rider svg {height:100%}
  .brand {height:104px;box-sizing:border-box;font-size:13px}
  .brand b {font-size:34px}
  .stButton button {min-height:34px;height:34px;padding:0 6px}
  .owl {height:calc(100vh - 346px);box-sizing:border-box}
  .owl svg {height:100%}
}
@media (max-width:640px) {.owl {display:none} .kpi b {font-size:24px} .kpi {flex-basis:45%}}
</style>
"""

OWL = """<div class="panel owl"><svg viewBox="30 55 420 930" role="img" aria-label="Owl under a crescent moon: midnight delivery, 00:00 to 04:00 IST"><g fill="#f9c6dc" opacity=".8"><circle cx="104" cy="88" r="2"/><circle cx="131" cy="70" r="2"/><circle cx="295" cy="82" r="2"/><circle cx="69" cy="148" r="2"/><circle cx="79" cy="178" r="2"/><circle cx="122" cy="187" r="2"/><circle cx="103" cy="229" r="2"/><circle cx="47" cy="272" r="2"/><circle cx="343" cy="340" r="2"/><circle cx="190" cy="331" r="2"/><circle cx="58" cy="375" r="2.5"/><circle cx="391" cy="382" r="2"/><circle cx="451" cy="439" r="2"/><circle cx="413" cy="543" r="2.5"/><circle cx="427" cy="579" r="2.5"/><circle cx="450" cy="601" r="2.5"/><circle cx="48" cy="532" r="2"/><circle cx="88" cy="603" r="2"/><circle cx="106" cy="673" r="2.5"/><circle cx="376" cy="655" r="2.5"/><circle cx="421" cy="685" r="2.5"/><circle cx="41" cy="803" r="2"/><circle cx="52" cy="900" r="2"/><circle cx="389" cy="931" r="2"/><circle cx="50" cy="967" r="2.5"/><circle cx="220" cy="968" r="2"/><circle cx="420" cy="130" r="2"/><circle cx="395" cy="215" r="2.5"/></g>
<path d="M254 127A99 99 0 1 0 332 298A100 100 0 0 1 254 127z" fill="#f9c6dc"/>
<path d="M130 450L148 360L199 405Q241 387 284 405L335 360L354 450z" fill="#6a1fb5"/><ellipse cx="241" cy="560" rx="130" ry="164" fill="#6a1fb5"/>
<ellipse cx="241" cy="623" rx="77" ry="93" fill="#f9c6dc"/><g fill="#fff"><circle cx="184" cy="495" r="56"/><circle cx="299" cy="495" r="56"/></g>
<g fill="#240046"><circle cx="184" cy="495" r="28"/><circle cx="299" cy="495" r="28"/></g><g fill="#fff"><circle cx="187" cy="485" r="9"/><circle cx="302" cy="485" r="9"/></g>
<path d="M219 540H264L241 585z" fill="#ff2e93"/><rect x="66" y="719" width="351" height="30" rx="15" fill="#6a1fb5"/>
<g fill="#ff2e93"><ellipse cx="197" cy="719" rx="14" ry="18"/><ellipse cx="287" cy="719" rx="14" ry="18"/></g>
<g text-anchor="middle" font-weight="700" fill="#fff"><text x="241" y="837" font-size="54">MIDNIGHT</text><text x="241" y="900" font-size="54" fill="#ff2e93">DELIVERY</text><text x="241" y="948" font-size="29" fill="#f9c6dc">00:00 – 04:00 IST</text></g></svg></div>"""

RIDER = """<div class="rider"><svg viewBox="140 70 1150 340" role="img" aria-label="Delivery rider on a scooter crossing the city at night"><path d="M243 94A53 53 0 1 0 282 184A53 53 0 0 1 243 94z" fill="#f9c6dc"/>
<g fill="#fff"><circle cx="388" cy="122" r="7"/><circle cx="605" cy="99" r="7"/><circle cx="502" cy="180" r="7"/><circle cx="422" cy="225" r="7"/><circle cx="914" cy="117" r="7"/><circle cx="1041" cy="168" r="7"/><circle cx="1189" cy="105" r="7"/></g><g fill="#6a1fb5"><rect x="157" y="248" width="106" height="126"/><rect x="272" y="191" width="82" height="183"/><rect x="367" y="271" width="116" height="103"/><rect x="960" y="213" width="93" height="161"/><rect x="1064" y="260" width="117" height="114"/><rect x="1193" y="180" width="82" height="194"/></g><g fill="#f9c6dc"><path d="M173 268h15v18h-15zM173 307h15v18h-15zM173 346h15v18h-15zM205 268h15v18h-15zM205 307h15v18h-15zM205 346h15v18h-15zM237 268h15v18h-15zM237 307h15v18h-15zM237 346h15v18h-15z"/><path d="M287 212h15v18h-15zM287 251h15v18h-15zM287 289h15v18h-15zM287 328h15v18h-15zM319 212h15v18h-15zM319 251h15v18h-15zM319 289h15v18h-15zM319 328h15v18h-15z"/><path d="M382 292h15v18h-15zM382 331h15v18h-15zM414 292h15v18h-15zM414 331h15v18h-15zM446 292h15v18h-15zM446 331h15v18h-15z"/><path d="M975 234h15v18h-15zM975 273h15v18h-15zM975 312h15v18h-15zM975 351h15v18h-15zM1007 234h15v18h-15zM1007 273h15v18h-15zM1007 312h15v18h-15zM1007 351h15v18h-15z"/><path d="M1080 280h15v18h-15zM1080 319h15v18h-15zM1112 280h15v18h-15zM1112 319h15v18h-15zM1144 280h15v18h-15zM1144 319h15v18h-15z"/><path d="M1208 200h15v18h-15zM1208 239h15v18h-15zM1208 278h15v18h-15zM1208 317h15v18h-15zM1240 200h15v18h-15zM1240 239h15v18h-15zM1240 278h15v18h-15zM1240 317h15v18h-15z"/></g><rect x="157" y="373" width="1116" height="11" fill="#ff2e93"/>
<path d="M506 254H590M473 294H555M524 334H612" stroke="#f9c6dc" stroke-width="12" stroke-linecap="round"/>
<path d="M617 300Q617 288 630 288H792L800 306L790 323H700L617 330z" fill="#fff"/><path d="M764 322H862L880 240H896L892 268L906 306H890L880 290L866 343H764z" fill="#fff"/>
<rect x="616" y="191" width="122" height="97" rx="14" fill="#ff2e93"/><rect x="662" y="191" width="30" height="97" fill="#f9c6dc"/>
<path d="M862 212L892 222L888 240L870 234z" fill="#f9c6dc"/><path d="M750 216L784 283L842 296V335" fill="none" stroke="#ff2e93" stroke-width="33" stroke-linejoin="round"/><path d="M757 213L864 223" stroke="#ff2e93" stroke-width="21" stroke-linecap="round"/>
<circle cx="774" cy="164" r="41" fill="#f9c6dc"/><path d="M728 164A46 47 0 0 1 820 164z" fill="#ff2e93"/>
<g fill="#240046" stroke="#fff" stroke-width="15"><circle cx="657" cy="346" r="41"/><circle cx="920" cy="346" r="41"/></g><g fill="#ff2e93"><circle cx="657" cy="346" r="13"/><circle cx="920" cy="346" r="13"/></g></svg></div>"""

PAGES = {"Overview": "Executive overview", "Orders & Revenue": "Orders and revenue",
         "Night Profitability": "Night profitability", "Customer Behavior": "Customer behaviour",
         "A/B Testing": "Free-delivery experiment"}


def cards(items):
    inner = "".join(f'<div class="kpi"><span>{k}</span><b>{v}</b></div>' for k, v in items)
    st.markdown(f'<div class="kpis">{inner}</div>', unsafe_allow_html=True)


def note(title, *lines, picture=""):
    st.markdown(f'<div class="note"><h4>{title}</h4><div>{"<br>".join(lines)}</div>{picture}</div>', unsafe_allow_html=True)


def show(fig, title, x="", y=""):
    fig.update_layout(title=dict(text=title, font=dict(size=14, color="#fff"), x=0.02, y=0.97, yanchor="top"), autosize=True,
                      legend_title_text="", margin=dict(l=8, r=12, t=36, b=8), font=dict(color="#fff", size=11),
                      paper_bgcolor="#240046", plot_bgcolor="#240046", legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom"))
    if fig.data and (fig.data[0].type == "pie" or len(fig.data) > 1):
        fig.update_layout(margin_t=56)  # room for the legend under the title
    if fig.data and fig.data[0].type == "indicator":
        fig.update_layout(margin=dict(l=30, r=40, t=50, b=8))
    if fig.data and fig.data[0].type in ("bar", "scatter"):
        fig.update_xaxes(title=x, gridcolor="#5a1a9e", automargin=True)
        fig.update_yaxes(title=y, gridcolor="#5a1a9e", automargin=True)
    if fig.data and fig.data[0].type == "bar" and fig.data[0].orientation != "h" and len(fig.data[0].x) and isinstance(fig.data[0].x[0], str):
        fig.update_xaxes(type="category")
    st.plotly_chart(fig, theme=None, height="stretch", config={"displayModeBar": False})


def table(df, title):
    st.markdown(f'<div class="tbl">{title}{df.to_html(index=False, border=0)}</div>', unsafe_allow_html=True)


def grid():
    """Two rows of three equal cells, as on the Power BI pages."""
    return [col.container(key=f"cell_{r * 3 + i + 1}") for r in range(2) for i, col in enumerate(st.columns(3))]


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


@st.dialog("Night profitability drill-down", width="large")
def drill(bands, night, cost):
    with st.container(key="cell_drill"):
        bar(bands, "band", "per_order", "Margin per order by hour band, ₹ (only night includes store cost)", text_auto=".2f")
    if night is None:
        st.caption("Store margins need night orders and all experiment groups.")
        return
    pick = st.selectbox("Stores in", sorted(night["city_clean"].astype(str).unique()))
    t = night[night["city_clean"] == pick].groupby("store_id", observed=True).agg(
        orders=("gmv", "size"), before=("contribution_before_store_inr", "sum"))
    t.index = t.index.astype(str)
    t["cost"] = cost.groupby("store_id")["store_night_cost_inr"].sum()
    t["margin"] = t["before"] - t["cost"]
    t["per_order"] = t["margin"] / t["orders"]
    t = t.sort_values("per_order").reset_index()
    t.columns = ["Store", "Night orders", "Before store cost ₹", "Store cost ₹", "Margin ₹", "Per order ₹"]
    st.dataframe(t.round(2), hide_index=True, width="stretch")


# ---------- frame ----------
st.markdown(CSS, unsafe_allow_html=True)
st.session_state.setdefault("page", "Overview")
side, main = st.columns([1.2, 6])
with side:
    st.markdown('<div class="panel brand"><b>ZEPTO</b>Online Grocery<br>Delivery</div>', unsafe_allow_html=True)
    for name in PAGES:
        st.button(name, key=name, width="stretch", type="primary" if st.session_state.page == name else "secondary",
                  on_click=lambda n=name: st.session_state.update(page=n))
    st.markdown(OWL, unsafe_allow_html=True)
page = st.session_state.page

weeks = sorted(orders["week"].unique())
label = lambda w: pd.Timestamp(w).strftime("%d %b")
with main:
    f0, f1, f2, f3, f4 = st.columns([2.6, 1, 1.5, 1, 1])
    f0.markdown(f'<div class="panel title"><div style="font-size:21px;line-height:1.3">Zepto Night Owl Analytics</div>'
                f'<div style="font-size:12px;color:#f9c6dc">Midnight Delivery Performance · {PAGES[page]}</div></div>',
                unsafe_allow_html=True)
    city = f1.selectbox("City", ["All"] + sorted(orders["city_clean"].cat.categories))
    first, last = f2.select_slider("Date (week starting)", options=weeks, value=(weeks[0], weeks[-1]), format_func=label)
    band = f3.selectbox("Night / Day / hours", ["All", "Day"] + BANDS)
    group = f4.selectbox("Experiment group", ["All", "control", "free_delivery"])

mask = orders["week"].between(first, last)
if city != "All":
    mask &= orders["city_clean"] == city
base = mask.copy()  # city and weeks only
if band == "Day":
    mask &= orders["daypart"] == "Day"
elif band != "All":
    mask &= orders["band"] == band
if group != "All":
    mask &= orders["experiment_group"] == group
df = orders[mask]
if df.empty:
    main.warning("No orders match these filters.")
    st.stop()

since = df[df["week"] >= LAUNCH]
night, day = since[since["daypart"] == "Night"], since[since["daypart"] == "Day"]
monday = lambda d: d - pd.to_timedelta(d.dt.weekday, unit="D")
cost = store_cost[monday(store_cost["order_date_ist"]).between(first, last)]
if city != "All":
    cost = cost[cost["city"] == city]
# Store cost is per store-night, so it cannot be split by experiment group.
can_night = group == "All" and len(night) > 0
night_margin = night["contribution_before_store_inr"].sum() - cost["store_night_cost_inr"].sum() if can_night else float("nan")
net = df.assign(net=df["gmv"] - df["refund"])
by_net = net.groupby("city_clean", observed=True, as_index=False)["net"].sum().sort_values("net")
since_part = since.groupby("daypart", observed=True).agg(gmv=("gmv", "sum"), refund=("refund", "sum"), aov=("gmv", "mean"),
                                                        on_time=("on_time", "mean")).reset_index()
since_part["refund_rate"] = since_part["refund"] / since_part["gmv"] * 100
since_part["on_time"] *= 100

with main:
    if page == "Overview":
        cards([("Total Delivered Orders", f"{len(df):,}"), ("Net GMV", money(net["net"].sum())),
               ("Unique Customers", f"{df['customer_id'].nunique():,}"), ("Average Order Value", money(df["gmv"].mean())),
               ("On-Time Delivery Percentage", pct(df["on_time"].sum(), len(df)))])
        a, b, c, d, e, f = grid()
        with a:
            bar(net.groupby("week", as_index=False)["net"].sum(), "week", "net", "Weekly net GMV")
        with b:
            parts = df.groupby("daypart", observed=True).size()
            fig = go.Figure(go.Pie(labels=parts.index.astype(str), values=parts.values, hole=.55, sort=False,
                                   marker=dict(colors=[PINK if p == "Day" else LIGHT for p in parts.index])))
            show(fig, "Night vs Day orders")
        with c:
            bar(by_net, "net", "city_clean", "Net GMV by city")
        with d:
            bar(df.groupby("order_hour_ist", as_index=False).size(), "order_hour_ist", "size", "Orders by hour (IST)")
        with e:
            share = len(night) / len(since) * 100 if len(since) else 0
            show(go.Figure(go.Indicator(mode="gauge+number", value=share, number=dict(suffix="%", valueformat=".1f"),
                                        gauge=dict(axis=dict(range=[0, 100]), bar=dict(color=PINK, thickness=1),
                                                   bgcolor="#e9e9e9"))), "Night share of orders since launch")
        with f:
            note("CFO view · full dataset", "Night loses ₹6.32 lakh after store costs (-₹21.52 per order).",
                 "All four cities are negative.", "Free delivery lifts night orders 14.9%.",
                 "Action: cut store-night cost, stop blanket waivers, retest.", picture=RIDER)

    elif page == "Orders & Revenue":
        cards([("Total Delivered Orders", f"{len(df):,}"), ("Total GMV", money(df["gmv"].sum())),
               ("Net GMV", money(net["net"].sum())), ("Refund Rate (of GMV)", f"{df['refund'].sum() / df['gmv'].sum():.2%}"),
               ("Average Order Value", money(df["gmv"].mean()))])
        a, b, c, d, e, f = grid()
        with a:
            line(df.groupby("week", as_index=False).size(), "week", "size", "Weekly delivered orders")
        with b:
            bar(since_part, "daypart", "aov", "AOV since launch: Night vs Day", text_auto=".2f")
        with c:
            bar(by_net, "net", "city_clean", "City ranking by net GMV")
        with d:
            bar(since_part, "daypart", "refund_rate", "Refund rate % since launch", text_auto=".2f")
        with e:
            bar(since_part, "daypart", "on_time", "On-time % since launch", text_auto=".1f")
        with f:
            note("Read with care", "Night promise is 15 min; day promise is 10 min.",
                 "Night is slower (12.5 vs 9.1 min) despite a higher on-time rate.", "Refunds are dated to the original order.")

    elif page == "Night Profitability":
        day_margin = day["contribution_before_store_inr"].sum() if len(day) else float("nan")
        cards([("Night Contribution Margin", money(night_margin)), ("Day Contribution Margin", money(day_margin)),
               ("Night Contribution Per Order", money(night_margin / len(night)) if can_night else "—"),
               ("Total Night Store Cost", money(cost["store_night_cost_inr"].sum()))])
        bands = since.groupby("band", observed=True).agg(orders=("gmv", "size"), total=("contribution_before_store_inr", "sum")).reset_index()
        if group == "All":
            bands.loc[bands["band"] == BANDS[0], "total"] -= cost["store_night_cost_inr"].sum()
        else:
            bands = bands[bands["band"] != BANDS[0]]
        bands["per_order"] = bands["total"] / bands["orders"]
        by_city = night.groupby("city_clean", observed=True).agg(orders=("gmv", "size"), before=("contribution_before_store_inr", "sum"))
        by_city.index = by_city.index.astype(str)
        by_city["store_cost"] = cost.groupby("city")["store_night_cost_inr"].sum()
        by_city["margin"] = by_city["before"] - by_city["store_cost"]
        by_city["per_order"] = by_city["margin"] / by_city["orders"]
        cities = by_city.reset_index() if can_night else by_city.reset_index().iloc[0:0]
        a, b, c, d, e, f = grid()
        with a:
            both = pd.DataFrame({"margin": ["Night (after store cost)", "Day (before store cost)"], "value": [night_margin, day_margin]})
            bar(both.dropna(), "margin", "value", "Night vs Day contribution", text_auto=".3s")
        with b:
            bar(cities.sort_values("margin", ascending=False), "margin", "city_clean", "Night contribution by city")
        with c:
            bar(df.groupby("order_hour_ist", as_index=False)["rider_cost_per_order"].mean(), "order_hour_ist",
                "rider_cost_per_order", "Rider cost per order by hour")
        with d:
            if can_night:
                wk = night.groupby("week")["contribution_before_store_inr"].sum()
                wc = cost.groupby(monday(cost["order_date_ist"]))["store_night_cost_inr"].sum()
                line((wk - wc.reindex(wk.index)).rename("margin").reset_index(), "week", "margin", "Weekly night contribution")
        with e:
            bar(cities.sort_values("per_order", ascending=False), "per_order", "city_clean", "Loss per night order", text_auto=".2f")
        with f:
            note("Store-cost basis", "₹2,300 per enabled store per night.",
                 "Day store costs are not supplied, so day margin is before store costs.",
                 "Store cost cannot be split by hour or experiment group.")
            if st.button("Drill down: hours and stores", width="stretch"):
                drill(bands, night if can_night else None, cost)
    elif page == "Customer Behavior":
        n = night.groupby("customer_id", observed=True).size()
        cards([("Unique Customers", f"{df['customer_id'].nunique():,}"), ("Night Customers", f"{len(n):,}"),
               ("Night Repeat Customers", f"{(n >= 2).sum():,}"), ("Night Repeat Rate", pct((n >= 2).sum(), len(n)))])
        per_city = night.groupby(["city_clean", "customer_id"], observed=True).size().rename("orders").reset_index()
        per_city["repeat"] = per_city["orders"] >= 2
        by_repeat = per_city.groupby("city_clean", observed=True).agg(night_customers=("orders", "size"), repeat_rate=("repeat", "mean"),
                                                                orders_per_customer=("orders", "mean")).reset_index()
        by_repeat["repeat_rate"] *= 100
        a, b, c, d, e, f = grid()
        with a:
            wk = pd.DataFrame({"All": df.groupby("week")["customer_id"].nunique(),
                               "Night": night.groupby("week")["customer_id"].nunique()}).reset_index()
            line(wk, "week", ["All", "Night"], "Weekly active customers")
        with b:
            bar(by_repeat.sort_values("repeat_rate"), "repeat_rate", "city_clean", "Night repeat rate by city (%)", text_auto=".1f")
        with c:
            per = n.reindex(df["customer_id"].unique(), fill_value=0)
            buckets = pd.cut(per, [-1, 0, 1, 3, 6, 10**9], labels=["0", "1", "2-3", "4-6", "7+"]).value_counts(sort=False)
            bar(buckets.rename_axis("night orders").reset_index(name="customers"), "night orders", "customers",
                "Customers by number of night orders")
        with d:
            active = df.groupby("daypart", observed=True)["customer_id"].nunique().reset_index(name="customers")
            bar(active, "daypart", "customers", "Active customers: Night vs Day")
        with e:
            show_t = by_repeat.assign(night_customers=by_repeat["night_customers"].map("{:,}".format), repeat_rate=by_repeat["repeat_rate"].map("{:.1f}%".format),
                                      orders_per_customer=by_repeat["orders_per_customer"].map("{:.2f}".format))
            table(show_t.set_axis(["City", "Night customers", "Repeat rate", "Night orders each"], axis=1), "Repeat indicators by city")
        with f:
            note("Not proof of retention", "Repeat = 2+ delivered night orders in the selected dates.",
                 "Only 8 weeks of night data exist.", "No causal or long-term retention claim is made.")

    else:
        pool = assigned_users if city == "All" else assigned_users[assigned_users["city"] == city]
        assigned = pool.groupby("experiment_group")["assigned"].sum()
        exp = orders[base & (orders["week"] >= LAUNCH) & (orders["daypart"] == "Night")]
        counts = exp.groupby("experiment_group", observed=True).size()
        counts.index = counts.index.astype(str)
        counts = counts.reindex(assigned.index, fill_value=0)
        rate = counts / assigned
        cards([("Free Delivery Assigned Users", f"{assigned['free_delivery']:,}"), ("Control Assigned Users", f"{assigned['control']:,}"),
               ("Free Orders Per Assigned User", f"{rate['free_delivery']:.3f}"),
               ("Control Orders Per Assigned User", f"{rate['control']:.3f}"),
               ("Percentage Lift", f"{rate['free_delivery'] / rate['control'] - 1:.1%}" if rate["control"] else "—")])
        weekly = exp.groupby(["week", "experiment_group"], observed=True).size().rename("n").reset_index()
        weekly["experiment_group"] = weekly["experiment_group"].astype(str)
        weekly["rate"] = weekly["n"] / weekly["experiment_group"].map(assigned)
        # Lift by city
        users = assigned_users.rename(columns={"city": "city_clean"}).set_index(["city_clean", "experiment_group"])["assigned"]
        nights = exp.astype({"city_clean": str, "experiment_group": str}).groupby(["city_clean", "experiment_group"]).size()
        per_user = (nights / users.reindex(nights.index)).unstack()
        lift = ((per_user["free_delivery"] / per_user["control"] - 1) * 100).rename("lift").reset_index() if len(per_user.columns) == 2 else pd.DataFrame()
        a, b, c, d, e, f = grid()
        with a:
            line(weekly, "week", "rate", "Weekly night orders per assigned user", color="experiment_group")
        with b:
            bar(rate.rename("rate").rename_axis("group").reset_index(), "group", "rate", "Free vs Control: night orders per user", text_auto=".3f")
        with c:
            bar(lift.sort_values("lift") if len(lift) else lift, "lift", "city_clean", "Lift by city (%)", text_auto=".1f")
        with d:
            who = exp.astype({"experiment_group": str}).groupby(["experiment_group", "customer_id"]).size().rename("n").reset_index()
            who["bucket"] = pd.cut(who["n"], [0, 1, 3, 6, 10**9], labels=["1", "2-3", "4-6", "7+"]).astype(str)
            freq = who.groupby(["bucket", "experiment_group"]).size().rename("customers").reset_index()
            zero = (assigned - who.groupby("experiment_group").size().reindex(assigned.index, fill_value=0)).rename("customers").reset_index()
            freq = pd.concat([zero.assign(bucket="0"), freq])
            bar(freq, "bucket", "customers", "Night ordering frequency by group", color="experiment_group", barmode="group")
        with e:
            summary = pd.DataFrame({"Group": assigned.index, "Assigned users": assigned.map("{:,}".format).values,
                                    "Night orders": counts.map("{:,}".format).values, "Per user": rate.map("{:.3f}".format).values})
            table(summary, "Experiment summary")
        with f:
            note("Full-data result", "Lift 14.9% (95% CI 10.1% to 19.8%).", "The lift fades from 37% in week 1 to about 0% in week 8.",
                 "Tests the fee waiver, not the launch of night delivery.", "Assigned = all 42,000 users in the experiment.",
                 "Night / Day and group filters do not apply here.")
