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
.hero{position:relative;overflow:hidden;background:linear-gradient(100deg,#FFFFFF 0%,#F4FAF6 55%,#E2F1E7 100%);
  border:1px solid #D7E6DC;border-radius:16px;padding:22px 30px;margin-bottom:18px;min-height:200px;
  display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap}
.hero:after{content:"";position:absolute;right:0;top:0;bottom:0;width:48%;background:url(data:image/jpeg;base64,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) right bottom/auto 100% no-repeat;
  opacity:.22;-webkit-mask-image:linear-gradient(to left,#000 35%,transparent);mask-image:linear-gradient(to left,#000 35%,transparent);pointer-events:none}
.hero>*{position:relative;z-index:1}
.hero-l{display:flex;flex-direction:column;gap:12px;max-width:640px}
.logo{background:#fff;border-radius:10px;padding:6px 12px;display:inline-flex;align-items:center;border:1px solid #E2EAE5;align-self:flex-start}
.logo img{height:40px;max-width:180px;object-fit:contain}
.eyebrow{font-size:.78rem;letter-spacing:.14em;text-transform:uppercase;color:#1A5C3E;font-weight:600}
.hl{font-size:1.85rem;font-weight:700;line-height:1.25;color:#1F2D3A}
.hl .num{color:#E07B00;font-size:2.5rem;font-weight:800}
.sub{color:#5b6b7c;font-size:.92rem;margin-top:2px}
.pill{background:#E2F1E7;color:#1A5C3E;border-radius:99px;padding:6px 14px;font-size:.85rem;white-space:nowrap;font-weight:600}
.kpi{background:#fff;border-radius:12px;padding:15px 18px;min-height:150px;box-shadow:0 1px 4px rgba(26,92,62,.12);height:100%}
.kpi .kl{font-size:.74rem;text-transform:uppercase;letter-spacing:.05em;color:#5b6b7c}
.kpi .kv{font-size:clamp(1.4rem,1.9vw,2rem);overflow-wrap:normal;font-weight:700;color:#1A5C3E;line-height:1.2;margin-top:2px}
.kpi .ks{font-size:.83rem;color:#5b6b7c}
.kpi.acc{background:#1A5C3E}.kpi.acc .kl,.kpi.acc .ks{color:#cfe6d9}.kpi.acc .kv{color:#fff}
.kpi.g .kv{color:#1F8A5B}.kpi.a .kv{color:#C77700}.kpi.r .kv{color:#C0392B}.kpi.n .kv{color:#6b7886}
.kpi.sm{padding:10px 14px}.kpi.sm .kv{font-size:1.5rem}
[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border-radius:12px;border:none!important;box-shadow:0 1px 4px rgba(26,92,62,.12)}
h4{color:#1A5C3E;font-size:1.02rem!important;font-weight:600!important;margin:0 0 4px 0!important;padding:0!important}
[data-baseweb="tab-list"]{gap:6px}
</style>""", unsafe_allow_html=True)

COLS = ["date", "worker", "type", "circle", "supervisor", "meters"]
TYPES = ["WC", "LTCT", "HTCT"]
TYPE_COLORS = {"WC": "#1A5C3E", "LTCT": "#3C8DAD", "HTCT": "#A3B1A8"}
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
_total = int(df["meters"].sum())
_first = min(df["date"]).strftime("%b %Y") if not df.empty else ""
st.markdown(f"""<div class="hero"><div class="hero-l">{logo_html()}
<div class="eyebrow">Meter Installation Dashboard</div>
<div class="hl">Inside Genus Power's Journey to<br><span class="num">{_total:,}</span> Smart Meter Installations in Kanpur</div>
<div class="sub">Genus Power Infrastructures Limited &nbsp;·&nbsp; Field team performance{(' &nbsp;·&nbsp; Installed since ' + _first) if _first else ''}</div></div>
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
with st.container(border=True):
    st.markdown("#### Meters installed per day")
    bars = alt.Chart(daily).mark_bar(size=14, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("date:T", title=None, axis=alt.Axis(format="%d %b", labelAngle=-45)),
        y=alt.Y("meters:Q", title=None),
        color=alt.Color("type:N", scale=alt.Scale(domain=list(TYPE_COLORS), range=list(TYPE_COLORS.values())),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("date:T", title="Date", format="%d %b %Y"), alt.Tooltip("type:N", title="Type"),
                 alt.Tooltip("meters:Q", title="Meters")])
    st.altair_chart(style_chart(bars.properties(height=270)), width="stretch")


def hbar(data, field, color, title):
    ch = alt.Chart(data).mark_bar(color=color, cornerRadiusTopRight=3, cornerRadiusBottomRight=3).encode(
        y=alt.Y("Worker:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
        x=alt.X(f"{field}:Q", title=None), tooltip=["Worker", field, "Days present"])
    return style_chart(ch.properties(height=300))


show_down = tot_down > 0
cols2 = st.columns(2) if show_down else [st.container()]
with cols2[0].container(border=True):
    st.markdown("#### Top 10 workers by meters")
    st.altair_chart(hbar(table.head(10), "Meters", "#1A5C3E", ""), width="stretch")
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
        chc = alt.Chart(ct).mark_bar(color="#1A5C3E", cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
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
