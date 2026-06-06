import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import urllib.parse
from datetime import datetime

st.set_page_config(page_title="ЮЗАЧ · АльфаЧат", layout="wide", page_icon="💬")

# ── Конфиг ──────────────────────────────────────────────────────────────────
SHEET_ID_CLIENTS  = "16Bkku_7mQ3pHLM_vYWiINw3OdESN1kkrXsxhrdXGXFw"
SHEET_GID_CLIENTS = "926135112"
SHEET_ID_MANAGERS  = "1M_ZAEemw8HhnSJ5FoBagH52tXzxwO7XuXmXBWUDxg9w"
SHEET_GID_MANAGERS = "226009318"

CHANNEL_TO_BL = {
    "PMRB_CHAT":      "РБ",
    "ADICC_CHAT":     "СВК",
    "ADICO_CHAT":     "СВК",
    "ACLUB_CHAT":     "А-клуб",
    "MAI_CHAT":       "Менеджер А-Инв.",
    "LPR_CHAT":       "Менеджер А-Инв.",
    "SVK_CHAT":       "СВК",
}
SKIP_CHANNELS = {"NONCLIENTSCHAT", "NONCLIENT_CHAT"}

BL_COLORS = {
    "СВК":             "#378ADD",
    "РБ":              "#D85A30",
    "СРБ":             "#7F77DD",
    "А-клуб":          "#1D9E75",
    "Менеджер А-Инв.": "#BA7517",
}
ALL_BL = ["СВК", "РБ", "А-клуб", "Менеджер А-Инв."]

MONTH_ORDER = [
    "янв'25","фев'25","мар'25","апр'25","май'25","июн'25",
    "июл'25","авг'25","сен'25","окт'25","ноя'25","дек'25",
    "янв'26","фев'26","мар'26","апр'26","май'26",
    "июн'26","июл'26","авг'26","сен'26","окт'26","ноя'26","дек'26",
]

# ── Загрузка ─────────────────────────────────────────────────────────────────
@st.cache_data(ttl=3600, show_spinner=False)
def load_clients() -> pd.DataFrame | None:
    url = (
        f"https://docs.google.com/spreadsheets/d/{SHEET_ID_CLIENTS}"
        f"/export?format=csv&gid={SHEET_GID_CLIENTS}"
    )
    try:
        df = pd.read_csv(url)
        return df
    except Exception as e:
        st.warning(f"Клиенты: {e}")
        return None

@st.cache_data(ttl=3600, show_spinner=False)
def load_managers() -> pd.DataFrame | None:
    url = (
        f"https://docs.google.com/spreadsheets/d/{SHEET_ID_MANAGERS}"
        f"/export?format=csv&gid={SHEET_GID_MANAGERS}"
    )
    try:
        df = pd.read_csv(url)
        return df
    except Exception as e:
        st.warning(f"Менеджеры: {e}")
        return None

def process(df_raw: pd.DataFrame, id_col: str) -> pd.DataFrame | None:
    if df_raw is None or df_raw.empty:
        return None
    cols = df_raw.columns.tolist()
    id_c, chan_c = cols[0], cols[1]
    month_cols = [
        c for c in cols[2:]
        if str(c).strip() and not str(c).startswith("Unnamed")
    ]
    df = df_raw[[id_c, chan_c] + month_cols].copy()
    df.columns = [id_col, "Канал"] + month_cols

    df = df[~df["Канал"].isin(SKIP_CHANNELS)]
    df["БЛ"] = df["Канал"].map(CHANNEL_TO_BL)
    df = df[df["БЛ"].notna()].copy()

    df_long = df.melt(
        id_vars=[id_col, "Канал", "БЛ"],
        value_vars=month_cols,
        var_name="Месяц",
        value_name="Сообщения",
    )
    df_long["Сообщения"] = (
        pd.to_numeric(df_long["Сообщения"], errors="coerce").fillna(0).astype(int)
    )
    df_long["Месяц"] = df_long["Месяц"].str.strip()
    # оставляем только известные месяцы
    df_long = df_long[df_long["Месяц"].isin(MONTH_ORDER)]
    return df_long

def sort_months(months):
    return sorted(months, key=lambda m: MONTH_ORDER.index(m) if m in MONTH_ORDER else 999)

# ── Агрегации ────────────────────────────────────────────────────────────────
def agg_mau(df, id_col, bl_filter, months):
    d = df[(df["Сообщения"] > 0) & df["БЛ"].isin(bl_filter) & df["Месяц"].isin(months)]
    r = d.groupby(["БЛ", "Месяц"])[id_col].nunique().reset_index()
    r.columns = ["БЛ", "Месяц", "MAU"]
    return r

def agg_msg(df, bl_filter, months):
    d = df[df["БЛ"].isin(bl_filter) & df["Месяц"].isin(months)]
    r = d.groupby(["БЛ", "Месяц"])["Сообщения"].sum().reset_index()
    return r

def agg_engagement(df, id_col, bl_filter, months):
    d = df[(df["Сообщения"] > 0) & df["БЛ"].isin(bl_filter) & df["Месяц"].isin(months)]
    mau = d.groupby(["БЛ", "Месяц"])[id_col].nunique().reset_index()
    mau.columns = ["БЛ", "Месяц", "MAU"]
    msg = d.groupby(["БЛ", "Месяц"])["Сообщения"].sum().reset_index()
    m = mau.merge(msg, on=["БЛ", "Месяц"])
    m["eng"] = (m["Сообщения"] / m["MAU"]).round(2)
    return m

# ── Графики ───────────────────────────────────────────────────────────────────
CHART_H = 320

def line_chart(data, x, y, color, title, y_label, months):
    fig = go.Figure()
    for bl in ALL_BL:
        d = data[data[color] == bl].set_index(x).reindex(months).reset_index()
        if d[y].sum() == 0:
            continue
        fig.add_trace(go.Scatter(
            x=d[x], y=d[y], name=bl, mode="lines+markers",
            line=dict(color=BL_COLORS.get(bl, "#999"), width=2),
            marker=dict(size=5),
            hovertemplate=f"<b>{bl}</b><br>%{{x}}: %{{y:,.0f}}<extra></extra>",
        ))
    fig.update_layout(
        title=title, height=CHART_H,
        margin=dict(l=0, r=0, t=36, b=0),
        legend=dict(orientation="h", y=-0.22, x=0),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, tickangle=-35),
        yaxis=dict(showgrid=True, gridcolor="rgba(128,128,128,0.15)", title=y_label),
        font=dict(size=12),
    )
    return fig

def bar_stacked(data, x, y, color, title, months):
    fig = go.Figure()
    for bl in ALL_BL:
        d = data[data[color] == bl].set_index(x).reindex(months).fillna(0).reset_index()
        if d[y].sum() == 0:
            continue
        fig.add_trace(go.Bar(
            x=d[x], y=d[y], name=bl,
            marker_color=BL_COLORS.get(bl, "#999"),
            hovertemplate=f"<b>{bl}</b><br>%{{x}}: %{{y:,.0f}}<extra></extra>",
        ))
    fig.update_layout(
        barmode="stack", title=title, height=CHART_H,
        margin=dict(l=0, r=0, t=36, b=0),
        legend=dict(orientation="h", y=-0.22, x=0),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, tickangle=-35),
        yaxis=dict(showgrid=True, gridcolor="rgba(128,128,128,0.15)"),
        font=dict(size=12),
    )
    return fig

def rating_bar(data, bl_col, val_col, title):
    data = data.sort_values(val_col, ascending=True)
    fig = go.Figure(go.Bar(
        x=data[val_col], y=data[bl_col], orientation="h",
        marker_color=[BL_COLORS.get(b, "#999") for b in data[bl_col]],
        text=data[val_col].apply(lambda v: f"{v:,.0f}"),
        textposition="outside",
        hovertemplate="<b>%{y}</b>: %{x:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        title=title, height=max(200, len(data) * 52 + 60),
        margin=dict(l=0, r=60, t=36, b=0),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=True, gridcolor="rgba(128,128,128,0.15)"),
        yaxis=dict(showgrid=False),
        font=dict(size=12),
    )
    return fig

# ── KPI ───────────────────────────────────────────────────────────────────────
def kpi_row(df_c, df_m, bl_sel, months_sel):
    last_m = months_sel[-1]
    prev_m = months_sel[-2] if len(months_sel) >= 2 else None
    cols = st.columns(5)

    def metric(col, label, df, id_col):
        if df is None:
            col.metric(label, "—")
            return
        cur = df[(df["Сообщения"] > 0) & (df["Месяц"] == last_m) & df["БЛ"].isin(bl_sel)][id_col].nunique()
        prev = df[(df["Сообщения"] > 0) & (df["Месяц"] == prev_m) & df["БЛ"].isin(bl_sel)][id_col].nunique() if prev_m else None
        delta = f"{cur - prev:+,}" if prev is not None else None
        col.metric(f"{label} ({last_m})", f"{cur:,}", delta=delta)

    metric(cols[0], "MAU клиентов",   df_c, "client_id")
    metric(cols[1], "MAU менеджеров", df_m, "manager_id")

    if df_c is not None:
        msg_c = df_c[df_c["БЛ"].isin(bl_sel) & df_c["Месяц"].isin(months_sel)]["Сообщения"].sum()
        cols[2].metric("Сообщений клиентов", f"{msg_c:,}")
    if df_m is not None:
        msg_m = df_m[df_m["БЛ"].isin(bl_sel) & df_m["Месяц"].isin(months_sel)]["Сообщения"].sum()
        cols[3].metric("Сообщений менеджеров", f"{msg_m:,}")
    if df_c is not None:
        d = df_c[(df_c["Сообщения"] > 0) & (df_c["Месяц"] == last_m) & df_c["БЛ"].isin(bl_sel)]
        if len(d) > 0:
            eng = d["Сообщения"].sum() / d["client_id"].nunique()
            cols[4].metric(f"msg/клиент ({last_m})", f"{eng:.1f}")

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    st.markdown("""
    <style>
    .block-container{padding-top:1.5rem;padding-bottom:1rem}
    [data-testid="metric-container"]{background:rgba(128,128,128,0.06);border-radius:10px;padding:12px 16px}
    </style>
    """, unsafe_allow_html=True)

    st.markdown("## 💬 ЮЗАЧ · АльфаЧат МЧП")
    st.caption(f"Обновлено: {datetime.now().strftime('%d.%m.%Y %H:%M')} · Данные: Google Sheets")

    with st.spinner("Загружаем данные..."):
        df_c = process(load_clients(),  "client_id")
        df_m = process(load_managers(), "manager_id")

    if df_c is None and df_m is None:
        st.error("❌ Не удалось загрузить данные. Проверьте доступ к Google Sheets.")
        st.stop()

    # Все месяцы из данных
    all_months = set()
    if df_c is not None: all_months |= set(df_c["Месяц"].unique())
    if df_m is not None: all_months |= set(df_m["Месяц"].unique())
    all_months = sort_months(list(all_months))

    # ── Sidebar ──
    st.sidebar.markdown("## 🎛 Фильтры")

    bl_sel = st.sidebar.multiselect("Бизнес-линии", ALL_BL, default=ALL_BL)
    if not bl_sel:
        bl_sel = ALL_BL

    st.sidebar.markdown("---")
    m_from, m_to = st.sidebar.select_slider(
        "Период", options=all_months,
        value=(all_months[0], all_months[-1])
    )

    st.sidebar.markdown("---")
    view = st.sidebar.radio("Показывать", ["Клиенты + Менеджеры", "Только клиенты", "Только менеджеры"])
    show_c = view != "Только менеджеры" and df_c is not None
    show_m = view != "Только клиенты"   and df_m is not None

    st.sidebar.markdown("---")
    chart_type = st.sidebar.radio("Тип графика", ["Линейный", "Столбчатый (стек)"])

    # Отфильтрованные месяцы
    i_from = MONTH_ORDER.index(m_from)
    i_to   = MONTH_ORDER.index(m_to)
    months_sel = [m for m in all_months if i_from <= MONTH_ORDER.index(m) <= i_to]

    # ── KPI ──
    kpi_row(df_c if show_c else None, df_m if show_m else None, bl_sel, months_sel)
    st.markdown("---")

    # ── Вкладки ──
    tab_names = []
    if show_c: tab_names.append("👤 MAU клиентов")
    if show_m: tab_names.append("🧑‍💼 MAU менеджеров")
    tab_names += ["💬 Сообщения", "📈 Вовлечённость", "🏆 Рейтинг БЛ"]
    tabs = st.tabs(tab_names)
    ti = 0

    def chart(fig):
        st.plotly_chart(fig, use_container_width=True)

    def pivot_table(data, val_col, months):
        pv = (
            data.pivot_table(index="БЛ", columns="Месяц", values=val_col, aggfunc="sum")
            .reindex(columns=months).fillna(0).astype(int)
        )
        st.dataframe(pv, use_container_width=True)

    # MAU клиентов
    if show_c:
        with tabs[ti]:
            mau_c = agg_mau(df_c, "client_id", bl_sel, months_sel)
            fig = (line_chart if chart_type == "Линейный" else bar_stacked)(
                mau_c, "Месяц", "MAU", "БЛ", "MAU клиентов по бизнес-линиям", "клиентов", months_sel)
            chart(fig)
            pivot_table(mau_c, "MAU", months_sel)
        ti += 1

    # MAU менеджеров
    if show_m:
        with tabs[ti]:
            mau_m = agg_mau(df_m, "manager_id", bl_sel, months_sel)
            fig = (line_chart if chart_type == "Линейный" else bar_stacked)(
                mau_m, "Месяц", "MAU", "БЛ", "MAU менеджеров по бизнес-линиям", "менеджеров", months_sel)
            chart(fig)
            pivot_table(mau_m, "MAU", months_sel)
        ti += 1

    # Сообщения
    with tabs[ti]:
        c1, c2 = st.columns(2)
        if show_c:
            msg_c = agg_msg(df_c, bl_sel, months_sel)
            fig = (line_chart if chart_type == "Линейный" else bar_stacked)(
                msg_c, "Месяц", "Сообщения", "БЛ", "Сообщения клиентов", "сообщений", months_sel)
            c1.plotly_chart(fig, use_container_width=True)
        if show_m:
            msg_m = agg_msg(df_m, bl_sel, months_sel)
            fig = (line_chart if chart_type == "Линейный" else bar_stacked)(
                msg_m, "Месяц", "Сообщения", "БЛ", "Сообщения менеджеров", "сообщений", months_sel)
            c2.plotly_chart(fig, use_container_width=True)
    ti += 1

    # Вовлечённость
    with tabs[ti]:
        c1, c2 = st.columns(2)
        if show_c:
            eng_c = agg_engagement(df_c, "client_id", bl_sel, months_sel)
            fig = line_chart(eng_c, "Месяц", "eng", "БЛ", "msg/клиент", "msg/клиент", months_sel)
            c1.plotly_chart(fig, use_container_width=True)
            c1.caption("Среднее кол-во сообщений от одного активного клиента в месяц")
        if show_m:
            eng_m = agg_engagement(df_m, "manager_id", bl_sel, months_sel)
            fig = line_chart(eng_m, "Месяц", "eng", "БЛ", "msg/менеджер", "msg/менеджер", months_sel)
            c2.plotly_chart(fig, use_container_width=True)
            c2.caption("Среднее кол-во сообщений от одного активного менеджера в месяц")
    ti += 1

    # Рейтинг БЛ
    with tabs[ti]:
        last_m = months_sel[-1]
        c1, c2 = st.columns(2)
        if show_c:
            d = df_c[(df_c["Сообщения"] > 0) & (df_c["Месяц"] == last_m) & df_c["БЛ"].isin(bl_sel)]
            r = d.groupby("БЛ")["client_id"].nunique().reset_index()
            r.columns = ["БЛ", "MAU"]
            c1.plotly_chart(rating_bar(r, "БЛ", "MAU", f"MAU клиентов · {last_m}"), use_container_width=True)
        if show_m:
            d = df_m[(df_m["Сообщения"] > 0) & (df_m["Месяц"] == last_m) & df_m["БЛ"].isin(bl_sel)]
            r = d.groupby("БЛ")["manager_id"].nunique().reset_index()
            r.columns = ["БЛ", "MAU"]
            c2.plotly_chart(rating_bar(r, "БЛ", "MAU", f"MAU менеджеров · {last_m}"), use_container_width=True)

    st.markdown("---")
    st.caption("АльфаЧат МЧП · Дашборд юзача · Данные обновляются вручную раз в месяц")

if __name__ == "__main__":
    main()
