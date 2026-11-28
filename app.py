import io, os, re
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Meter Install Dashboard", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.6rem;max-width:1200px}
[data-testid="stMetricValue"]{font-weight:700}
h1,h2,h3{font-weight:600}
</style>""", unsafe_allow_html=True)

COLS = ["date", "worker", "meters"]
LOCAL = "data.csv"          # used only if Google Sheet is not set up (temporary on Streamlit Cloud)


# ---------------------------------------------------------------- storage
def _secret(key, default=None):
    try:
        return st.secrets[key]
    except Exception:
        return default


def _use_sheet():
    return _secret("gcp_service_account") is not None and _secret("sheet_id") is not None


def _worksheet():
    import gspread
    gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
    return gc.open_by_key(st.secrets["sheet_id"]).sheet1


@st.cache_data(ttl=30, show_spinner="Loading data...")
def load():
    if _use_sheet():
        vals = _worksheet().get_all_values()
        df = pd.DataFrame(vals[1:], columns=COLS) if len(vals) > 1 else pd.DataFrame(columns=COLS)
    elif os.path.exists(LOCAL):
        df = pd.read_csv(LOCAL, dtype=str)
    else:
        df = pd.DataFrame(columns=COLS)
    if df.empty:
        return pd.DataFrame({"date": pd.Series(dtype="object"), "worker": pd.Series(dtype="object"),
                             "meters": pd.Series(dtype="int64")})
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["meters"] = pd.to_numeric(df["meters"], errors="coerce").fillna(0).astype(int)
    return df


def save(df):
    out = df.sort_values(["date", "worker"]).copy()
    out["date"] = out["date"].astype(str)
    if _use_sheet():
        ws = _worksheet()
        ws.clear()
        ws.update([COLS] + out[COLS].astype(str).values.tolist(), value_input_option="RAW")
    else:
        out[COLS].to_csv(LOCAL, index=False)
    load.clear()


# ---------------------------------------------------------------- upload parsing
def guess(headers, patterns, skip=()):
    for pat in patterns:
        for i, h in enumerate(headers):
            if i not in skip and re.search(pat, str(h).lower()):
                return i
    return None


def read_upload(f):
    name = f.name.lower()
    if name.endswith((".csv", ".txt")):
        head = pd.read_csv(f, nrows=0)
        f.seek(0)
        reader = lambda cols: pd.read_csv(f, usecols=cols)
    else:
        head = pd.read_excel(f, nrows=0)
        f.seek(0)
        reader = lambda cols: pd.read_excel(f, usecols=cols)
    headers = [str(h) for h in head.columns]
    d = guess(headers, [r"^installation$", r"installation date|installed on|submitted on", r"date|tarikh"])
    w = guess(headers, [r"created by", r"installer|worker|technician|engineer|employee name|lineman", r"\bname\b|naam"], skip=(d,))
    m = guess(headers, [r"^meters?(\s*installed)?$|^(no\.? of |total )?meters?\s*(installed|count|done)$"], skip=(d, w))
    return headers, d, w, m, reader


def aggregate(raw, hd, hw, hm):
    df = pd.DataFrame({"date": pd.to_datetime(raw[hd], errors="coerce", dayfirst=True).dt.date,
                       "worker": raw[hw].astype(str).str.split().str.join(" ")})
    df["meters"] = 1 if hm is None else pd.to_numeric(raw[hm], errors="coerce").fillna(0).clip(lower=0).round().astype(int)
    df = df.dropna(subset=["date"])
    df = df[(df.worker != "") & (df.worker.str.lower() != "nan")]
    return df.groupby(["date", "worker"], as_index=False)["meters"].sum()


# ---------------------------------------------------------------- calculations
def month_tables(df, month, target, absent_down):
    m = df[df["date"].map(lambda d: d.strftime("%Y-%m")) == month]
    p = m.pivot_table(index="worker", columns="date", values="meters", aggfunc="sum")
    p = p.reindex(sorted(p.columns), axis=1)
    present = p.notna().to_numpy()
    dates = list(p.columns)
    down = np.zeros_like(present)
    working = np.zeros(len(dates), dtype=bool)
    if len(p):
        working = present.sum(axis=0) >= 0.3 * len(p)
    if absent_down and len(p):
        first = present.argmax(axis=1)
        idx = np.arange(len(dates))[None, :]
        down = (~present) & (idx >= first[:, None]) & working[None, :]
    vals = p.fillna(0).to_numpy()
    pres_days = present.sum(axis=1)
    met = ((vals >= target) & present).sum(axis=1)
    table = pd.DataFrame({
        "Worker": p.index,
        "Meters": vals.sum(axis=1).astype(int),
        "Days present": pres_days,
        "Days down": down.sum(axis=1),
        "Days target met": met,
        "Target %": np.where(pres_days > 0, met / np.maximum(pres_days, 1) * 100, 0).round(0).astype(int),
        "Avg / day": np.where(pres_days > 0, vals.sum(axis=1) / np.maximum(pres_days, 1), 0).round(1),
    }).sort_values("Meters", ascending=False).reset_index(drop=True)
    return p, present, down, dates, working, table


def grid_table(p, down, dates):
    vals = p.to_numpy()
    cells = [["DOWN" if down[i, j] else ("" if np.isnan(vals[i, j]) else int(vals[i, j]))
              for j in range(len(dates))] for i in range(len(p))]
    g = pd.DataFrame(cells, columns=[d.strftime("%d-%b") for d in dates], dtype=object)
    g.insert(0, "Worker", list(p.index))
    g["Total"] = p.fillna(0).sum(axis=1).astype(int).to_numpy()
    return g


def to_excel(table, grid):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        table.to_excel(xw, sheet_name="Monthly", index=False)
        grid.to_excel(xw, sheet_name="DayWise", index=False)
    return buf.getvalue()


# ---------------------------------------------------------------- sidebar (admin upload)
df = load()
with st.sidebar:
    st.header("Settings")
    target = st.number_input("Daily target (meters)", 1, 50, 5)
    absent_down = st.checkbox("No row on a working day = Down", True)
    st.divider()
    st.subheader("Admin: add daily file")
    pwd = st.text_input("Password", type="password")
    admin_pwd = _secret("admin_password")
    if pwd and admin_pwd and pwd == admin_pwd:
        up = st.file_uploader("Excel or CSV", type=["xlsx", "xls", "csv"])
        if up is not None:
            try:
                headers, d, w, m, reader = read_upload(up)
                hd = st.selectbox("Date column", headers, index=d if d is not None else 0)
                hw = st.selectbox("Worker name column", headers, index=w if w is not None else 0)
                opts = ["Each row = 1 meter"] + headers
                hm = st.selectbox("Meters column", opts, index=(m + 1) if m is not None else 0)
                if st.button("Save for everyone", type="primary"):
                    cols = [hd, hw] + ([] if hm == opts[0] else [hm])
                    raw = reader(list(dict.fromkeys(cols)))
                    new = aggregate(raw, hd, hw, None if hm == opts[0] else hm)
                    if new.empty:
                        st.error("No valid rows found. Check the column choices.")
                    else:
                        old = load()
                        merged = pd.concat([old[~old["date"].isin(new["date"].unique())], new], ignore_index=True)
                        save(merged)
                        st.success(f"Saved {new['date'].nunique()} days, {int(new['meters'].sum())} meters.")
                        st.rerun()
            except Exception as e:
                st.error(f"Could not read the file: {e}")
        if st.button("Delete a day..."):
            st.session_state["del"] = True
        if st.session_state.get("del") and not df.empty:
            dd = st.selectbox("Day to delete", sorted(df["date"].unique(), reverse=True))
            if st.button("Confirm delete"):
                save(df[df["date"] != dd]); st.session_state["del"] = False; st.rerun()
    elif pwd:
        st.error("Wrong password")
    if not _use_sheet():
        st.warning("Google Sheet not connected. Data is temporary.")


# ---------------------------------------------------------------- main page
st.title("Meter Install Dashboard")
if df.empty:
    st.info("No data yet. The admin can add the first file from the sidebar.")
    st.stop()

months = sorted({d.strftime("%Y-%m") for d in df["date"]}, reverse=True)
month = st.selectbox("Month", months, format_func=lambda x: pd.Timestamp(x + "-01").strftime("%B %Y"))
p, present, down, dates, working, table = month_tables(df, month, target, absent_down)
tot_m, tot_p, tot_met = int(table["Meters"].sum()), int(table["Days present"].sum()), int(table["Days target met"].sum())
c = st.columns(4)
c[0].metric("Meters this month", f"{tot_m:,}", f"{len(dates)} days, {len(table)} workers", delta_color="off")
c[1].metric("Workers who were down", int((table["Days down"] > 0).sum()), f"{int(table['Days down'].sum())} days down in total", delta_color="off")
c[2].metric(f"Target met ({target}+ meters)", f"{round(tot_met * 100 / tot_p) if tot_p else 0}%", f"{tot_met} of {tot_p} worker-days", delta_color="off")
c[3].metric("Avg meters / worker / day", f"{tot_m / tot_p:.1f}" if tot_p else "0.0", f"vs target of {target}", delta_color="off")

# ---- day report
st.subheader("Report for the day")
today = pd.Timestamp.today().date()
default_ix = dates.index(today) if today in dates else len(dates) - 1
cA, cB = st.columns(2)
day = cA.selectbox("Day", dates[::-1], index=len(dates) - 1 - default_ix, format_func=lambda d: d.strftime("%d %b %Y (%a)"))
pick = cB.selectbox("Worker", ["All workers"] + sorted(p.index, key=str.lower))
j = dates.index(day)
rows = []
for i, wname in enumerate(p.index):
    if present[i, j]:
        v = int(p.iat[i, j]); status = "Target met" if v >= target else "Below"
    else:
        v = 0; status = "Down" if down[i, j] else "No entry"
    rows.append((wname, status, v))
day_df = pd.DataFrame(rows, columns=["Worker", "Status", "Meters"])
cc = st.columns(5)
for col, (label, key) in zip(cc[:4], [("Met target", "Target met"), ("Below target", "Below"), ("Down", "Down"), ("No entry", "No entry")]):
    col.metric(label, int((day_df.Status == key).sum()))
cc[4].metric("Total meters", int(day_df.Meters.sum()))
st.caption("No entry = no installation recorded for that worker on this day. Down = no entry on a normal working day.")
order = {"Target met": 0, "Below": 1, "Down": 2, "No entry": 3}
show = day_df if pick == "All workers" else day_df[day_df.Worker == pick]
show = show.sort_values(by=["Status", "Meters", "Worker"], key=lambda s: s.map(order) if s.name == "Status" else (-s if s.name == "Meters" else s.str.lower()))
colors = {"Target met": "#d6efdd", "Below": "#fbeec6", "Down": "#f9dada", "No entry": "#eeeeee"}
st.dataframe(show.style.map(lambda v: f"background-color:{colors[v]}" if v in colors else "", subset=["Status"]),
             hide_index=True, width="stretch", height=min(520, 38 + 35 * len(show)))

# ---- monthly
st.subheader("Monthly report by worker")
grid = grid_table(p, down, dates)
st.dataframe(table, hide_index=True, width="stretch", height=420)
st.download_button("Download Excel", to_excel(table, grid), f"meter-report-{month}.xlsx",
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

st.subheader("Day by day")
def _c(v):
    if v == "DOWN": return "background-color:#f9dada"
    if v == "": return ""
    return "background-color:#d6efdd" if int(v) >= target else "background-color:#fbeec6"
gs = grid.astype(str)
st.dataframe(gs.style.map(_c, subset=gs.columns[1:-1]), hide_index=True, width="stretch")
