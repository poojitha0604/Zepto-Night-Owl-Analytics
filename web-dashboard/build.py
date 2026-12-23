"""Builds index.html from the three CSVs in the repository root. Run: python build.py"""
import base64, gzip, json
from pathlib import Path
import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
root = here.parent
m = pd.read_csv(root / "Download_Main_Dashboard_Dataset.csv.csv", low_memory=False)
r = pd.read_csv(root / "Download_Refund_Dataset.csv.csv")
s = pd.read_csv(root / "Download_Night_Store_Cost_Dataset.csv.csv")

start = pd.Timestamp("2026-08-03")
day = lambda col: (pd.to_datetime(col) - start).dt.days
cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
stores = sorted(m.store_id.unique())
store_city = m.drop_duplicates("store_id").set_index("store_id").city_clean
refund = m.order_id.map(r.set_index("original_order_id").gmv)  # dated to the original order

assert ((m.daypart == "Night") == (m.order_hour_ist < 4)).all()
assert m.delivered_minutes.notna().all() and (m.delivered_minutes % 1 == 0).all()

cols = [  # order matters: the page reads them back in this order
    day(m.order_date_ist).to_numpy("<u1"),
    m.order_hour_ist.to_numpy("<u1"),
    m.store_id.map({v: i for i, v in enumerate(stores)}).to_numpy("<u1"),
    (m.on_time.astype(int) + 2 * refund.notna() + 4 * (m.experiment_group == "free_delivery")).to_numpy("<u1"),
    pd.factorize(m.customer_id)[0].astype("<u2"),
    np.rint(m.gmv * 100).to_numpy("<i4"),
    np.rint(-refund.fillna(0) * 100).to_numpy("<i4"),
    np.rint(m.contribution_before_store_inr * 10000).to_numpy("<i4"),
    m.rider_cost_per_order.to_numpy("<u1"),
]
blob = base64.b64encode(gzip.compress(b"".join(c.tobytes() for c in cols), 9, mtime=0)).decode()
meta = {
    "n": len(m), "customers": int(m.customer_id.nunique()), "cities": cities,
    "storeCity": [cities.index(store_city[x]) for x in stores],
    "storeCost": [[int(d), stores.index(x), float(c)] for d, x, c in
                  zip(day(s.order_date_ist), s.store_id, s.store_night_cost_inr)],
}
html = (here / "template.html").read_text(encoding="utf-8")
html = html.replace("__META__", json.dumps(meta, separators=(",", ":"))).replace("__DATA__", blob)
(here / "index.html").write_text(html, encoding="utf-8")
print("index.html written")
