import base64, io, os, re
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

LOGO = next((n for n in ("logo.png", "logo.jpg", "logo.jpeg", "logo.webp", "logo.svg") if os.path.exists(n)), None)
st.set_page_config(page_title="Meter Install Dashboard", page_icon=LOGO or "⚡", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1rem;max-width:1280px}
header[data-testid="stHeader"]{background:transparent}
.hero{background:linear-gradient(135deg,#14365F 0%,#1F4A7C 100%);color:#fff;border-radius:14px;padding:18px 22px;
  display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:16px}
.hero-l{display:flex;align-items:center;gap:16px}
.logo{background:#fff;border-radius:10px;padding:6px 12px;display:flex;align-items:center}
.logo img{height:42px;max-width:180px;object-fit:contain}
.ttl{font-size:1.55rem;font-weight:700;line-height:1.2}
.sub{opacity:.82;font-size:.92rem;margin-top:2px}
.pill{background:rgba(255,255,255,.16);border-radius:99px;padding:6px 14px;font-size:.85rem;white-space:nowrap}
.kpi{background:#fff;border-radius:12px;padding:15px 18px;box-shadow:0 1px 4px rgba(20,54,95,.12);height:100%}
.kpi .kl{font-size:.74rem;text-transform:uppercase;letter-spacing:.05em;color:#5b6b7c}
.kpi .kv{font-size:2rem;font-weight:700;color:#14365F;line-height:1.2;margin-top:2px}
.kpi .ks{font-size:.83rem;color:#5b6b7c}
.kpi.acc{background:#14365F}.kpi.acc .kl,.kpi.acc .ks{color:#c6d4e6}.kpi.acc .kv{color:#fff}
.kpi.g .kv{color:#1F8A5B}.kpi.a .kv{color:#C77700}.kpi.r .kv{color:#C0392B}.kpi.n .kv{color:#6b7886}
.kpi.sm{padding:10px 14px}.kpi.sm .kv{font-size:1.5rem}
[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border-radius:12px;border:none!important;box-shadow:0 1px 4px rgba(20,54,95,.12)}
h4{color:#14365F;font-size:1.02rem!important;font-weight:600!important;margin:0 0 4px 0!important;padding:0!important}
[data-baseweb="tab-list"]{gap:6px}
</style>""", unsafe_allow_html=True)

COLS = ["date", "worker", "type", "circle", "supervisor", "meters"]
TYPES = ["WC", "LTCT", "HTCT"]
TYPE_COLORS = {"WC": "#14365F", "LTCT": "#4F81B5", "HTCT": "#9AA9BA"}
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


@st.cache_data(ttl=300, show_spinner="Loading data...")
def load():
    df = None
    if _use_sheet():
        vals = _worksheet().get_all_values()
        if len(vals) > 1:
            df = pd.DataFrame(vals[1:], columns=vals[0])
    elif os.path.exists(LOCAL):
        df = pd.read_csv(LOCAL, dtype=str)
    if df is None or df.empty:
        return pd.DataFrame({"date": pd.Series(dtype="object"), "worker": pd.Series(dtype="object"),
                             "type": pd.Series(dtype="object"), "circle": pd.Series(dtype="object"),
                             "supervisor": pd.Series(dtype="object"), "meters": pd.Series(dtype="int64")})
    if "type" not in df.columns:
        df["type"] = "WC"
    df["type"] = df["type"].fillna("").replace("", "WC")
    for c in ("circle", "supervisor"):
        if c not in df.columns:
            df[c] = ""
        df[c] = df[c].fillna("").replace("", "Unknown")
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["meters"] = pd.to_numeric(df["meters"], errors="coerce").fillna(0).astype(int)
    return df[COLS]


def _norm(x):
    return " ".join(str(x).split()).lower()


def _wid(x):
    m = re.search(r"-\s*([0-9A-Za-z]+)\s*$", str(x))
    return m.group(1).lower() if m else None


@st.cache_data(ttl=300, show_spinner=False)
def load_map():
    """Technician -> supervisor list given by the admin (overrides the supervisor in the reports)."""
    if _use_sheet():
        try:
            import gspread
            gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
            vals = gc.open_by_key(st.secrets["sheet_id"]).worksheet("Mapping").get_all_values()
            return pd.DataFrame(vals[1:], columns=["worker", "supervisor"]) if len(vals) > 1 else None
        except Exception:
            return None
    return pd.read_csv("mapping.csv", dtype=str) if os.path.exists("mapping.csv") else None


def save_map(mp):
    mp = mp[["worker", "supervisor"]].astype(str)
    if _use_sheet():
        import gspread
        gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
        book = gc.open_by_key(st.secrets["sheet_id"])
        try:
            ws = book.worksheet("Mapping")
        except gspread.WorksheetNotFound:
            ws = book.add_worksheet("Mapping", rows=1000, cols=2)
        ws.clear()
        ws.update([["worker", "supervisor"]] + mp.values.tolist(), value_input_option="RAW")
    else:
        mp.to_csv("mapping.csv", index=False)
    load_map.clear()


def apply_map(df):
    mp = load_map()
    if mp is None or mp.empty:
        return df
    byname, byid, bynm = {}, {}, {}
    for w, sp in zip(mp["worker"], mp["supervisor"]):
        sp = str(sp).strip()
        sp = "Not assigned" if sp in ("", "0", "nan", "None") else sp
        byname[_norm(w)] = sp
        if _wid(w):
            byid[_wid(w)] = sp
        else:
            bynm[_norm(w)] = sp          # sheet entry without an ID: match on the name alone
    def find(w):
        n = _norm(w)
        if n in byname:
            return byname[n]
        if _wid(w) and _wid(w) in byid:
            return byid[_wid(w)]
        base = _norm(re.sub(r"\s*-\s*[0-9A-Za-z]+\s*$", "", str(w)))
        return bynm.get(base, "Not in list")
    df = df.copy()
    df["supervisor"] = [find(w) for w in df["worker"]]
    return df


def read_map_file(f):
    """Reads the supervisor sheet even when the column names are not on the first row."""
    raw = (pd.read_csv(f, header=None, dtype=str) if f.name.lower().endswith(".csv")
           else pd.read_excel(f, header=None, dtype=str))
    hi = 0
    for i in range(min(15, len(raw))):
        if raw.iloc[i].astype(str).str.lower().str.contains(r"technician|worker|created by", regex=True).any():
            hi = i
            break
    names, seen = [], {}
    for j, c in enumerate(raw.iloc[hi]):
        c = str(c).strip() if pd.notna(c) else f"Column {j + 1}"
        seen[c] = seen.get(c, 0) + 1
        names.append(c if seen[c] == 1 else f"{c} ({seen[c]})")
    out = raw.iloc[hi + 1:].reset_index(drop=True)
    out.columns = names
    return out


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
        reader = lambda cols: pd.read_csv(f, usecols=cols, low_memory=False)
    else:
        head = pd.read_excel(f, nrows=0)
        f.seek(0)
        reader = lambda cols: pd.read_excel(f, usecols=cols)
    headers = [str(h) for h in head.columns]
    d = guess(headers, [r"^installation$", r"installation date|installed on|submitted on", r"date|tarikh"])
    w = guess(headers, [r"created by", r"installer|worker|technician|engineer|employee name|lineman", r"\bname\b|naam"], skip=(d,))
    m = guess(headers, [r"^meters?(\s*installed)?$|^(no\.? of |total )?meters?\s*(installed|count|done)$"], skip=(d, w))
    t = guess(headers, [r"^installation type$"], skip=(d, w))
    c = guess(headers, [r"^circle name$", r"^circle$"], skip=(d, w))
    sv = guess(headers, [r"^supervisor name$", r"^supervisor$"], skip=(d, w))
    return headers, d, w, m, t, c, sv, reader


def _clean(series):
    return series.fillna("").astype(str).str.split().str.join(" ").str.title()


def aggregate(raw, hd, hw, hm, ht, fixed_type, hc=None, hs=None):
    df = pd.DataFrame({"date": pd.to_datetime(raw[hd], errors="coerce", dayfirst=True).dt.date,
                       "worker": raw[hw].astype(str).str.split().str.join(" ")})
    if ht is not None and fixed_type is None:
        df["type"] = raw[ht].astype(str).str.upper().str.extract(r"(LTCT|HTCT|WC)", expand=False)
    else:
        df["type"] = fixed_type
    df["circle"] = _clean(raw[hc]) if hc is not None else ""
    df["supervisor"] = _clean(raw[hs]) if hs is not None else ""
    df["meters"] = 1 if hm is None else pd.to_numeric(raw[hm], errors="coerce").fillna(0).clip(lower=0).round().astype(int)
    df = df.dropna(subset=["date", "type"])
    df = df[(df.worker != "") & (df.worker.str.lower() != "nan")]
    return df.groupby(["date", "worker", "type", "circle", "supervisor"], as_index=False)["meters"].sum()


# ---------------------------------------------------------------- calculations
@st.cache_data(show_spinner=False)
def month_tables(df, month, target, absent_down):
    m = df[df["date"].map(lambda d: d.strftime("%Y-%m")) == month]
    p = m.pivot_table(index="worker", columns="date", values="meters", aggfunc="sum")
    p = p.reindex(sorted(p.columns), axis=1)
    present = p.notna().to_numpy()
    dates = list(p.columns)
    down = np.zeros_like(present)
    working = np.zeros(len(dates), dtype=bool)
    # "Down" is only worked out for the WC field team, in months that have WC data
    core = p.index.isin(m.loc[m["type"] == "WC", "worker"].unique())
    if len(p) and core.any():
        working = present[core].sum(axis=0) >= 0.3 * core.sum()
        if absent_down:
            first = present.argmax(axis=1)
            idx = np.arange(len(dates))[None, :]
            down = (~present) & (idx >= first[:, None]) & working[None, :] & core[:, None]
    vals = p.fillna(0).to_numpy()
    pres_days = present.sum(axis=1)
    met = ((vals >= target) & present).sum(axis=1)
    cols = {"Worker": p.index}
    if len(m):
        cs = (m.groupby(["worker", "circle"])["meters"].sum().reset_index()
              .sort_values("meters", ascending=False).drop_duplicates("worker").set_index("worker")["circle"])
        sv = (m.groupby(["worker", "supervisor"])["meters"].sum().reset_index().sort_values("meters", ascending=False)
              .groupby("worker")["supervisor"].agg(", ".join))
        cols["Circle"] = cs.reindex(p.index).fillna("Unknown").to_numpy()
        cols["Supervisor"] = sv.reindex(p.index).fillna("Unknown").to_numpy()
    cols["Meters"] = vals.sum(axis=1).astype(int)
    tp = m.pivot_table(index="worker", columns="type", values="meters", aggfunc="sum")
    for t in TYPES:
        if t in tp.columns:
            cols[t] = tp[t].reindex(p.index).fillna(0).astype(int).to_numpy()
    cols.update({
        "Days present": pres_days,
        "Days down": down.sum(axis=1),
        "Days target met": met,
        "Target %": np.where(pres_days > 0, met / np.maximum(pres_days, 1) * 100, 0).round(0).astype(int),
        "Avg / day": np.where(pres_days > 0, vals.sum(axis=1) / np.maximum(pres_days, 1), 0).round(1)})
    table = pd.DataFrame(cols).sort_values("Meters", ascending=False).reset_index(drop=True)
    return p, present, down, dates, working, table


@st.cache_data(show_spinner=False)
def grid_table(p, down, dates):
    vals = p.to_numpy()
    cells = [["DOWN" if down[i, j] else ("" if np.isnan(vals[i, j]) else int(vals[i, j]))
              for j in range(len(dates))] for i in range(len(p))]
    g = pd.DataFrame(cells, columns=[d.strftime("%d-%b") for d in dates], dtype=object)
    g.insert(0, "Worker", list(p.index))
    g["Total"] = p.fillna(0).sum(axis=1).astype(int).to_numpy()
    return g


@st.cache_data(show_spinner=False)
def sup_tables(mdf):
    """Which technicians worked under which supervisor, from the records themselves."""
    if mdf.empty:
        return pd.DataFrame(), pd.DataFrame()
    tp = mdf.pivot_table(index=["supervisor", "worker"], columns="type", values="meters", aggfunc="sum", fill_value=0)
    tcols = [t for t in TYPES if t in tp.columns]
    det = tp[tcols].copy()
    det["Meters"] = det.sum(axis=1)
    circ = (mdf.groupby(["supervisor", "worker", "circle"])["meters"].sum().reset_index()
            .sort_values("meters", ascending=False).drop_duplicates(["supervisor", "worker"])
            .set_index(["supervisor", "worker"])["circle"])
    det.insert(0, "Circle", circ.reindex(det.index).to_numpy())
    det["Days worked"] = mdf.groupby(["supervisor", "worker"])["date"].nunique().reindex(det.index).to_numpy()
    det = det.reset_index().rename(columns={"supervisor": "Supervisor", "worker": "Technician"})
    det = det.sort_values(["Supervisor", "Meters"], ascending=[True, False], key=lambda s: s.str.lower() if s.name == "Supervisor" else s)
    sc = mdf.groupby("supervisor")["circle"].agg(lambda s: ", ".join(sorted(set(s))))
    summ = det.groupby("Supervisor").agg(Technicians=("Technician", "nunique"), Meters=("Meters", "sum")).reset_index()
    summ.insert(1, "Circle", summ["Supervisor"].map(sc))
    return summ.sort_values("Meters", ascending=False).reset_index(drop=True), det.reset_index(drop=True)


@st.cache_data(show_spinner=False)
def circle_table(mdf):
    if mdf.empty:
        return pd.DataFrame()
    tp = mdf.pivot_table(index="circle", columns="type", values="meters", aggfunc="sum", fill_value=0)
    out = pd.DataFrame({"Circle": tp.index,
                        "Technicians": mdf.groupby("circle")["worker"].nunique().reindex(tp.index).to_numpy(),
                        "Supervisors": mdf.groupby("circle")["supervisor"].nunique().reindex(tp.index).to_numpy()})
    for t in TYPES:
        if t in tp.columns:
            out[t] = tp[t].to_numpy()
    out["Meters"] = tp.sum(axis=1).to_numpy()
    out["Avg / technician"] = (out["Meters"] / out["Technicians"].clip(lower=1)).round(1)
    return out.sort_values("Meters", ascending=False).reset_index(drop=True)


@st.cache_data(show_spinner=False)
def to_excel(table, grid, bysup):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        table.to_excel(xw, sheet_name="Monthly", index=False)
        grid.to_excel(xw, sheet_name="DayWise", index=False)
        bysup.to_excel(xw, sheet_name="BySupervisor", index=False)
    return buf.getvalue()


# ---------------------------------------------------------------- sidebar (admin upload)
df = apply_map(load())
with st.sidebar:
    st.header("Settings")
    target = st.number_input("Daily target (meters, all types together)", 1, 50, 5)
    absent_down = st.checkbox("No row on a working day = Down (WC team)", True)
    st.divider()
    st.subheader("Admin: add daily file")
    pwd = st.text_input("Password", type="password")
    admin_pwd = _secret("admin_password")
    if pwd and admin_pwd and pwd == admin_pwd:
        up = st.file_uploader("Excel or CSV", type=["xlsx", "xls", "csv"])
        if up is not None:
            try:
                headers, d, w, m, t, c, sv, reader = read_upload(up)
                hd = st.selectbox("Date column", headers, index=d if d is not None else 0)
                hw = st.selectbox("Worker name column", headers, index=w if w is not None else 0)
                opts = ["Each row = 1 meter"] + headers
                hm = st.selectbox("Meters column", opts, index=(m + 1) if m is not None else 0)
                topts = (["Auto (from Installation Type column)"] if t is not None else []) + TYPES
                ty = st.selectbox("Meter type", topts)
                nopt = ["— none —"] + headers
                hc = st.selectbox("Circle column", nopt, index=(c + 1) if c is not None else 0)
                hs = st.selectbox("Supervisor column", nopt, index=(sv + 1) if sv is not None else 0)
                st.caption("A file only replaces earlier data of the same type and the same dates.")
                if st.button("Save for everyone", type="primary"):
                    fixed = None if ty.startswith("Auto") else ty
                    hc = None if hc == nopt[0] else hc
                    hs = None if hs == nopt[0] else hs
                    cols = [hd, hw] + ([] if hm == opts[0] else [hm]) + ([headers[t]] if fixed is None else []) + [x for x in (hc, hs) if x]
                    raw = reader(list(dict.fromkeys(cols)))
                    new = aggregate(raw, hd, hw, None if hm == opts[0] else hm, headers[t] if t is not None else None, fixed, hc, hs)
                    if new.empty:
                        st.error("No valid rows found. Check the column choices.")
                    else:
                        old = load()
                        keys = set(zip(new["date"], new["type"]))
                        keep = old[[(a, b) not in keys for a, b in zip(old["date"], old["type"])]]
                        save(pd.concat([keep, new], ignore_index=True))
                        per = new.groupby("type")["meters"].sum().to_dict()
                        st.success(f"Saved {new['date'].nunique()} days: " + ", ".join(f"{k} {v}" for k, v in per.items()) + " meters.")
                        st.rerun()
            except Exception as e:
                st.error(f"Could not read the file: {e}")
        with st.expander("Supervisor list (technician → supervisor)"):
            mf = st.file_uploader("Excel or CSV with technician and supervisor", type=["xlsx", "xls", "csv"], key="mapf")
            if mf is not None:
                try:
                    mdf0 = read_map_file(mf)
                    mh = list(mdf0.columns)
                    gw = guess(mh, [r"technician|worker|created by|name"]) or 0
                    gs = guess(mh, [r"supervis"]) or (1 if len(mh) > 1 else 0)
                    mw = st.selectbox("Technician column", mh, index=gw, key="mw")
                    ms = st.selectbox("Supervisor column", mh, index=gs, key="ms")
                    if st.button("Save supervisor list"):
                        mp = mdf0[[mw, ms]].dropna().rename(columns={mw: "worker", ms: "supervisor"})
                        mp = mp[mp["worker"].str.strip() != ""].drop_duplicates("worker", keep="last")
                        save_map(mp)
                        st.success(f"Saved {len(mp)} technicians.")
                        st.rerun()
                except Exception as e:
                    st.error(f"Could not read the file: {e}")
            cur = load_map()
            st.caption(f"{0 if cur is None else len(cur)} technicians in the list. Technicians who are not in the list show as \"Not in list\".")
        if st.button("Delete a day..."):
            st.session_state["del"] = True
        if st.session_state.get("del") and not df.empty:
            dd = st.selectbox("Day to delete (all types)", sorted(df["date"].unique(), reverse=True))
            if st.button("Confirm delete"):
                save(df[df["date"] != dd]); st.session_state["del"] = False; st.rerun()
    elif pwd:
        st.error("Wrong password")
    if not _use_sheet():
        st.warning("Google Sheet not connected. Data is temporary.")


# ---------------------------------------------------------------- main page
def logo_html():
    if not LOGO:
        return ""
    ext = LOGO.rsplit(".", 1)[1]
    mime = {"svg": "image/svg+xml", "jpg": "image/jpeg"}.get(ext, f"image/{ext}")
    b64 = base64.b64encode(open(LOGO, "rb").read()).decode()
    return f'<div class="logo"><img src="data:{mime};base64,{b64}"></div>'


def kpi(col, label, value, sub="", cls=""):
    col.markdown(f'<div class="kpi {cls}"><div class="kl">{label}</div><div class="kv">{value}</div>'
                 f'<div class="ks">{sub}</div></div>', unsafe_allow_html=True)


def style_chart(ch):
    return ch.configure_axis(grid=True, gridColor="#E6EBF1", domain=False, tickColor="#E6EBF1",
                             labelColor="#5b6b7c", titleColor="#5b6b7c").configure_view(strokeWidth=0)


last = max(df["date"]) if not df.empty else None
st.markdown(f"""<div class="hero"><div class="hero-l">{logo_html()}<div>
<div class="ttl">Meter Installation Dashboard</div>
<div class="sub">Genus Power Infrastructures Limited &nbsp;·&nbsp; Field team performance</div></div></div>
<div class="pill">{('Data till ' + last.strftime('%d %b %Y')) if last else 'No data yet'}</div></div>""",
            unsafe_allow_html=True)

if df.empty:
    st.info("No data yet. The admin can add the first file from the sidebar.")
    st.stop()

avail = [t for t in TYPES if t in set(df["type"])]
fc1, fc2, fc3 = st.columns([1, 1.5, 1.5])
sel_type = fc2.selectbox("Meter type", ["All types"] + avail)
sel_types = avail if sel_type == "All types" else [sel_type]
df_full = df[df["type"].isin(sel_types)]
all_circles = sorted(set(df["circle"]))
sel_circle = fc3.selectbox("Circle", ["All circles"] + all_circles)
if sel_circle != "All circles":
    df = df[df["circle"] == sel_circle]
df = df[df["type"].isin(sel_types)]
if df.empty:
    st.info("No data for this selection.")
    st.stop()
months = sorted({d.strftime("%Y-%m") for d in df["date"]}, reverse=True)
month = fc1.selectbox("Month", months, format_func=lambda x: pd.Timestamp(x + "-01").strftime("%B %Y"))
p, present, down, dates, working, table = month_tables(df, month, target, absent_down)
mdf = df[df["date"].map(lambda d: d.strftime("%Y-%m") == month)]
has_wc = bool((mdf["type"] == "WC").any())
tot_m, tot_p, tot_met = int(table["Meters"].sum()), int(table["Days present"].sum()), int(table["Days target met"].sum())
tot_down = int(table["Days down"].sum())
pct = round(tot_met * 100 / tot_p) if tot_p else 0
by_type = mdf.groupby("type")["meters"].sum().to_dict()
type_line = " · ".join(f"{t} {by_type[t]:,}" for t in TYPES if t in by_type)

_cm = df_full[df_full["date"].map(lambda d: d.strftime("%Y-%m") == month)].groupby("circle")["meters"].sum()
_cm = _cm[_cm.index != "Unknown"] if (_cm.index != "Unknown").any() else _cm
k = st.columns(5)
if len(_cm):
    kpi(k[4], "Top circle", _cm.idxmax(), f"{int(_cm.max()):,} meters · {_cm.max() * 100 / _cm.sum():.0f}% of total", "acc")
else:
    kpi(k[4], "Top circle", "–", "")
kpi(k[0], "Meters this month", f"{tot_m:,}", f"{len(dates)} days · {len(table)} workers<br>{type_line}", "acc")
if has_wc and absent_down:
    _nd = int((table["Days down"] > 0).sum())
    _wd = int(np.sum(working))
    _mx = int(table["Days down"].max()) if len(table) else 0
    kpi(k[1], "Workers who were down", _nd,
        f"{_wd} working days this month<br>On average {tot_down / max(_nd, 1):.1f} days down each · most: {_mx} days")
else:
    kpi(k[1], "Workers who were down", "–", "Needs WC data and the Down setting")
_ld = p.iloc[:, -1].fillna(0) if p.shape[1] else pd.Series(dtype=float)
_lw = int((_ld > 0).sum())
_lm = int((_ld >= target).sum())
_lname = pd.Timestamp(dates[-1]).strftime("%d %b") if len(dates) else ""
kpi(k[2], f"Target met ({target}+ meters)", _lm, f"of {_lw} workers who worked on {_lname}<br>(latest day with data)")
kpi(k[3], "Avg meters / worker / day", f"{tot_m / tot_p:.1f}" if tot_p else "0.0", f"vs target of {target}")
st.write("")

# ---- charts
daily = mdf.groupby(["date", "type"], as_index=False)["meters"].sum()
daily["date"] = pd.to_datetime(daily["date"])
r1a, r1b = st.columns([2, 1])
with r1a.container(border=True):
    st.markdown("#### Meters installed per day")
    bars = alt.Chart(daily).mark_bar(size=14, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("date:T", title=None, axis=alt.Axis(format="%d %b", labelAngle=-45)),
        y=alt.Y("meters:Q", title=None),
        color=alt.Color("type:N", scale=alt.Scale(domain=list(TYPE_COLORS), range=list(TYPE_COLORS.values())),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("date:T", title="Date", format="%d %b %Y"), alt.Tooltip("type:N", title="Type"),
                 alt.Tooltip("meters:Q", title="Meters")])
    st.altair_chart(style_chart(bars.properties(height=270)), width="stretch")
with r1b.container(border=True):
    st.markdown("#### Target performance")
    parts = pd.DataFrame({"Status": ["Target met", "Below target", "Down"],
                          "Days": [tot_met, tot_p - tot_met, tot_down]})
    if parts["Days"].sum() > 0:
        arc = alt.Chart(parts).mark_arc(innerRadius=62, outerRadius=100).encode(
            theta="Days:Q",
            color=alt.Color("Status:N", scale=alt.Scale(domain=["Target met", "Below target", "Down"],
                                                       range=["#2E7D5B", "#D9A441", "#B94A48"]),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Status:N", "Days:Q"])
        mid = alt.Chart(pd.DataFrame({"t": [f"{pct}%"]})).mark_text(size=30, fontWeight="bold", color="#14365F").encode(text="t:N")
        st.altair_chart((arc + mid).properties(height=270).configure_view(strokeWidth=0), width="stretch")
        st.caption("Share of worker-days")


def hbar(data, field, color, title):
    ch = alt.Chart(data).mark_bar(color=color, cornerRadiusTopRight=3, cornerRadiusBottomRight=3).encode(
        y=alt.Y("Worker:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
        x=alt.X(f"{field}:Q", title=None), tooltip=["Worker", field, "Days present"])
    return style_chart(ch.properties(height=300))


show_down = tot_down > 0
cols2 = st.columns(2) if show_down else [st.container()]
with cols2[0].container(border=True):
    st.markdown("#### Top 10 workers by meters")
    st.altair_chart(hbar(table.head(10), "Meters", "#14365F", ""), width="stretch")
if show_down:
    with cols2[1].container(border=True):
        st.markdown("#### Most days down")
        dn = table.sort_values(["Days down", "Meters"], ascending=[False, True]).head(10)
        st.altair_chart(hbar(dn, "Days down", "#B94A48", ""), width="stretch")
st.write("")

# ---- reports
view = st.selectbox("Report", ["Day report", "Monthly report", "By supervisor", "By circle", "Day by day"], key="view")


@st.fragment
def day_report(p, present, down, dates, target, mdf, info):
    today = pd.Timestamp.today().date()
    default_ix = dates.index(today) if today in dates else len(dates) - 1
    cA, cB = st.columns(2)
    day = cA.selectbox("Day", dates[::-1], index=len(dates) - 1 - default_ix, format_func=lambda d: d.strftime("%d %b %Y (%a)"))
    pick = cB.selectbox("Worker", ["All workers"] + sorted(p.index, key=str.lower))
    j = dates.index(day)
    tcols = [t for t in TYPES if t in set(mdf["type"])]
    dt = mdf[mdf["date"] == day].pivot_table(index="worker", columns="type", values="meters", aggfunc="sum")
    dtd = dt.to_dict("index")
    dday = mdf[mdf["date"] == day]
    cm = dday.groupby("worker")["circle"].agg(lambda s: ", ".join(sorted(set(s)))).to_dict()
    svm = dday.groupby("worker")["supervisor"].agg(lambda s: ", ".join(sorted(set(s)))).to_dict()
    rows = []
    for i, wname in enumerate(p.index):
        if present[i, j]:
            v = int(p.iat[i, j]); status = "Target met" if v >= target else "Below"
        else:
            v = 0; status = "Down" if down[i, j] else "No entry"
        per = [int(x) if pd.notna(x) else 0 for x in (dtd.get(wname, {}).get(t) for t in tcols)]
        ci, si = info.get(wname, ("Unknown", "Unknown"))
        rows.append((wname, cm.get(wname, ci), svm.get(wname, si), status, v, *per))
    day_df = pd.DataFrame(rows, columns=["Worker", "Circle", "Supervisor", "Status", "Meters"] + tcols)
    cc = st.columns(5)
    for col, (label, key, cls) in zip(cc[:4], [("Met target", "Target met", "g"), ("Below target", "Below", "a"),
                                               ("Down", "Down", "r"), ("No entry", "No entry", "n")]):
        kpi(col, label, int((day_df.Status == key).sum()), "", "sm " + cls)
    kpi(cc[4], "Total meters", int(day_df.Meters.sum()), "", "sm")
    st.caption("No entry = no installation recorded for that worker on this day. Down = no entry on a normal working day (WC team).")
    order = {"Target met": 0, "Below": 1, "Down": 2, "No entry": 3}
    show = day_df if pick == "All workers" else day_df[day_df.Worker == pick]
    show = show.sort_values(by=["Status", "Meters", "Worker"],
                            key=lambda s: s.map(order) if s.name == "Status" else (-s if s.name == "Meters" else s.str.lower()))
    colors = {"Target met": "#d6efdd", "Below": "#fbeec6", "Down": "#f9dada", "No entry": "#eeeeee"}
    st.dataframe(show.style.map(lambda v: f"background-color:{colors[v]}" if v in colors else "", subset=["Status"]),
                 hide_index=True, width="stretch", height=min(520, 38 + 35 * len(show)))


if view == "Day report":
    day_report(p, present, down, dates, target, mdf, dict(zip(table["Worker"], zip(table["Circle"], table["Supervisor"]))))
elif view == "Monthly report":
    grid = grid_table(p, down, dates)
    st.dataframe(table, hide_index=True, width="stretch", height=460)
    st.download_button("Download Excel", to_excel(table, grid, sup_tables(mdf)[1]), f"meter-report-{month}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
elif view == "By supervisor":
    summ, det = sup_tables(mdf)
    st.caption("Technicians are listed under every supervisor name written in their records. "
               "A technician can appear under more than one supervisor. Supervisor names are typed in the form, "
               "so different spellings show as different supervisors.")
    cs1, cs2 = st.columns([2, 1])
    pick_s = cs1.selectbox("Supervisor", ["All supervisors"] + list(summ["Supervisor"]))
    k2 = st.columns(3)
    sel = det if pick_s == "All supervisors" else det[det["Supervisor"] == pick_s]
    kpi(k2[0], "Supervisors", summ["Supervisor"].nunique() if pick_s == "All supervisors" else 1, "", "sm")
    kpi(k2[1], "Technician entries", len(sel), "", "sm")
    kpi(k2[2], "Meters", int(sel["Meters"].sum()), "", "sm")
    st.write("")
    if pick_s == "All supervisors":
        st.markdown("#### Supervisor summary")
        st.dataframe(summ, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(summ)))
    st.markdown("#### Technicians under " + ("each supervisor" if pick_s == "All supervisors" else pick_s))
    st.dataframe(sel, hide_index=True, width="stretch", height=min(560, 38 + 35 * len(sel)))
elif view == "By circle":
    ct = circle_table(mdf)
    st.dataframe(ct, hide_index=True, width="stretch")
    if len(ct):
        chc = alt.Chart(ct).mark_bar(color="#14365F", cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
            x=alt.X("Circle:N", title=None, sort="-y"), y=alt.Y("Meters:Q", title=None),
            tooltip=["Circle", "Technicians", "Supervisors", "Meters"])
        st.altair_chart(style_chart(chc.properties(height=260)), width="stretch")
else:
    grid = grid_table(p, down, dates)

    def _c(v):
        if v == "DOWN": return "background-color:#f9dada"
        if v == "": return ""
        return "background-color:#d6efdd" if int(v) >= target else "background-color:#fbeec6"
    gs = grid.astype(str)
    st.dataframe(gs.style.map(_c, subset=gs.columns[1:-1]), hide_index=True, width="stretch")
