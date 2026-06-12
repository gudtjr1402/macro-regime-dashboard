
import warnings, numpy as np, pandas as pd
import plotly.graph_objects as go
import streamlit as st
warnings.filterwarnings("ignore")

REGIME_META = {
    1: {"name":"Reflation",   "color":"#E67E22","emoji":"🟠","cond":"금리↑ & 경기 확장"},
    2: {"name":"Stagflation", "color":"#E74C3C","emoji":"🔴","cond":"금리↑ & 경기 수축"},
    3: {"name":"Goldilocks",  "color":"#27AE60","emoji":"🟢","cond":"금리↓ & 경기 확장"},
    4: {"name":"Deflation",   "color":"#3498DB","emoji":"🔵","cond":"금리↓ & 경기 수축"},
}
ASSET_LABELS = {"KOSPI":"KOSPI","KTB_ETF":"장기채ETF","REIT_ETF":"리츠ETF",
                "GOLD":"금","OIL":"원유","CASH":"현금"}
REGIME_WEIGHTS = {
    1:{"KOSPI":0.25,"KTB_ETF":0.05,"REIT_ETF":0.20,"GOLD":0.25,"OIL":0.10,"CASH":0.15},
    2:{"KOSPI":0.10,"KTB_ETF":0.05,"REIT_ETF":0.05,"GOLD":0.30,"OIL":0.20,"CASH":0.30},
    3:{"KOSPI":0.40,"KTB_ETF":0.15,"REIT_ETF":0.20,"GOLD":0.10,"OIL":0.05,"CASH":0.10},
    4:{"KOSPI":0.10,"KTB_ETF":0.45,"REIT_ETF":0.10,"GOLD":0.15,"OIL":0.05,"CASH":0.15},
}
ASSET_COLORS = {"KOSPI":"#3498DB","KTB_ETF":"#27AE60","REIT_ETF":"#9B59B6",
                "GOLD":"#F1C40F","OIL":"#E67E22","CASH":"#95A5A6"}

@st.cache_data
def load_data():
    df_r = pd.read_excel("macro_regime.xlsx", sheet_name="monthly_regime", index_col=0).sort_index()
    df_r.index = pd.to_datetime(df_r.index)
    try:
        df_a  = pd.read_excel("macro_allocation.xlsx", sheet_name="allocation_signal", index_col=0).sort_index()
        df_a.index = pd.to_datetime(df_a.index)
        df_bt = pd.read_excel("macro_allocation.xlsx", sheet_name="backtest", index_col=0).sort_index()
        df_bt.index = pd.to_datetime(df_bt.index)
    except Exception:
        df_a = df_bt = pd.DataFrame()
    return df_r, df_a, df_bt

st.set_page_config(page_title="매크로 레짐 대시보드", page_icon="📊", layout="wide")
df_r, df_a, df_bt = load_data()
cur_row = df_r.dropna(subset=["regime"]).iloc[-1]
cur_r   = int(cur_row["regime"])
cur_dt  = df_r.index[-1].strftime("%Y-%m")

# ── 헤더 ──────────────────────────────────────────────────────────
st.markdown(f"""<div style='padding:12px 0'>
<h2>📊 한국 매크로 레짐 기반 동적 자산배분 대시보드</h2>
<p style='color:gray;font-size:13px'>출처: 금투협 · ECOS · FinanceDataReader | 기준: {cur_dt}</p>
</div>""", unsafe_allow_html=True)

st.markdown(f"""<div style='background:{REGIME_META[cur_r]["color"]};color:white;padding:10px 18px;
border-radius:8px;display:inline-block;margin-bottom:16px'>
<b style='font-size:20px'>{REGIME_META[cur_r]["emoji"]} 현재 레짐: {REGIME_META[cur_r]["name"]}</b>
&nbsp;&nbsp;<span style='font-size:14px'>{REGIME_META[cur_r]["cond"]}</span></div>""",
unsafe_allow_html=True)

# ── 지표 메트릭 ───────────────────────────────────────────────────
mc = st.columns(5)
for col, (lbl, dcol) in zip(mc, [("기준금리","BASE_RATE"),("CD 91일물","CD_91D"),
    ("국고채 3년","KTB_3Y"),("금융조건점수","monetary_score"),("실물조건점수","economic_score")]):
    if dcol in df_r.columns:
        s = df_r[dcol].dropna()
        v = s.iloc[-1]; d = s.diff().iloc[-1] if len(s)>1 else 0
        col.metric(lbl, f"{v:.2f}", f"{d:+.2f}")
    else:
        col.metric(lbl, "N/A")

st.divider()

# ── 레짐 히스토리 ─────────────────────────────────────────────────
st.subheader("📅 레짐 히스토리")
df_rr = df_r.dropna(subset=["regime"]).copy()
df_rr.index = pd.to_datetime(df_rr.index)
fig_h = go.Figure()
for i,(idx,row) in enumerate(df_rr.iterrows()):
    r   = int(row["regime"])
    end = df_rr.index[i+1] if i+1<len(df_rr) else idx+pd.DateOffset(months=1)
    fig_h.add_shape(type="rect", x0=idx, x1=end, y0=0, y1=1,
                    fillcolor=REGIME_META[r]["color"], opacity=0.7, line_width=0)
for r, m in REGIME_META.items():
    fig_h.add_trace(go.Scatter(x=[None], y=[None], mode="markers",
                               marker=dict(size=12, color=m["color"]),
                               name=f"{m["emoji"]} {m["name"]}"))
fig_h.update_layout(
    height=140, showlegend=True,
    legend=dict(orientation="h", y=-0.5, x=0),
    xaxis=dict(type="date", range=[df_rr.index[0], df_rr.index[-1]]),
    yaxis=dict(visible=False, range=[0,1]),
    margin=dict(t=10, b=10, l=0, r=0),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)"
)
st.plotly_chart(fig_h, use_container_width=True)

st.divider()

# ── 국고채 수익률 곡선 + 금융·실물 조건 점수 ──────────────────────
c1, c2 = st.columns(2)
tenors = [("KTB_1Y","1Y"),("KTB_3Y","3Y"),("KTB_5Y","5Y"),("KTB_10Y","10Y")]
avail  = [(c,l) for c,l in tenors if c in df_r.columns]
with c1:
    fig_yc = go.Figure()
    if avail:
        df_c  = df_r[[c for c,_ in avail]].dropna(how="all")
        cur_  = df_c.iloc[-1]
        past_ = df_c.iloc[-4] if len(df_c)>=4 else df_c.iloc[0]
        fig_yc.add_trace(go.Scatter(x=[l for _,l in avail], y=cur_.values, name="현재",
                                    line=dict(color="#3498DB",width=2), mode="lines+markers"))
        fig_yc.add_trace(go.Scatter(x=[l for _,l in avail], y=past_.values, name="3개월전",
                                    line=dict(color="#aaa",width=1.5,dash="dash"), mode="lines+markers"))
    fig_yc.update_layout(title="국고채 수익률 곡선", height=280, margin=dict(t=36,b=20,l=0,r=0),
        legend=dict(orientation="h",y=-0.3),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_yc, use_container_width=True)
with c2:
    fig_sc = go.Figure()
    if "monetary_score" in df_r.columns:
        fig_sc.add_trace(go.Scatter(x=df_r.index, y=df_r["monetary_score"], name="금융조건",
                                    line=dict(color="#E74C3C",width=2)))
    if "economic_score" in df_r.columns:
        fig_sc.add_trace(go.Scatter(x=df_r.index, y=df_r["economic_score"], name="실물조건",
                                    line=dict(color="#3498DB",width=2)))
    fig_sc.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.5)
    fig_sc.update_layout(title="금융·실물 조건 점수", height=280, margin=dict(t=36,b=20,l=0,r=0),
        legend=dict(orientation="h",y=-0.3),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_sc, use_container_width=True)

st.divider()

# ── 자산배분 탭 ───────────────────────────────────────────────────
st.subheader("📌 레짐별 자산배분")
tabs = st.tabs([f"{REGIME_META[r]["emoji"]} {REGIME_META[r]["name"]}" for r in [1,2,3,4]])
for tab, r in zip(tabs, [1,2,3,4]):
    with tab:
        tc1, tc2 = st.columns(2)
        with tc1:
            w = REGIME_WEIGHTS[r]
            fig_pie = go.Figure(go.Pie(
                labels=[ASSET_LABELS.get(k,k) for k in w], values=list(w.values()),
                hole=0.5, textinfo="label+percent"))
            fig_pie.update_layout(title=f"{REGIME_META[r]["emoji"]} {REGIME_META[r]["name"]}",
                height=280, margin=dict(t=40,b=10,l=0,r=0), showlegend=False,
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig_pie, use_container_width=True)
        with tc2:
            st.markdown(f"**조건**: {REGIME_META[r]["cond"]}")
            st.dataframe(pd.DataFrame(
                [{"자산":ASSET_LABELS.get(k,k),"비중":f"{v*100:.0f}%"} for k,v in w.items()]
            ), use_container_width=True, hide_index=True)

st.divider()

# ── 백테스트 ──────────────────────────────────────────────────────
st.subheader("📈 백테스트 성과")
if not df_bt.empty and "strategy_cum" in df_bt.columns:

    # 성과 지표 계산
    bt = df_bt["strategy_cum"].dropna()
    start_dt = bt.index[0].strftime("%Y-%m")
    end_dt   = bt.index[-1].strftime("%Y-%m")
    n_months = len(bt)
    n_years  = n_months / 12
    total_ret = (bt.iloc[-1] / 100 - 1) * 100
    ann_ret = ((bt.iloc[-1] / 100) ** (1/n_years) - 1) * 100
    if "strategy_ret" in df_bt.columns:
        rets = df_bt["strategy_ret"].dropna()
    else:
        rets = bt.pct_change().dropna()
    ann_vol   = rets.std() * (12**0.5)
    sharpe  = ann_ret / ann_vol if ann_vol > 0 else 0

    # 성과 지표 박스
    st.markdown(f"""<div style='background:#f0f4f8;border-radius:10px;padding:14px 24px;margin-bottom:16px'>
    <b>■ 전략 성과 ({start_dt} ~ {end_dt})</b><br>
    <span style='font-size:15px'>
    &nbsp; 누적 수익률 : <b>{total_ret:.1f}%</b> &nbsp;|&nbsp;
    연환산 수익률 : <b>{ann_ret:.1f}%</b> &nbsp;|&nbsp;
    연환산 변동률 : <b>{ann_vol:.1f}%</b> &nbsp;|&nbsp;
    샤프 비율 : <b>{sharpe:.2f}</b>
    </span></div>""", unsafe_allow_html=True)

    # 자산배분 비중 차트
    w_cols = [c for c in df_a.columns if c.startswith("w_")]
    if not df_a.empty and w_cols:
      fig_alloc = go.Figure()
      for col in w_cols:
        asset = col.replace("w_", "")
        fig_alloc.add_trace(go.Bar(
            x=df_a.index, y=df_a[col],
            name=ASSET_LABELS.get(asset, asset),
            marker_color=ASSET_COLORS.get(asset, "#999"),
        ))
    fig_alloc.update_layout(
        title="월별 자산배분 비중", height=280,
        barmode="stack",
        margin=dict(t=36,b=20,l=0,r=0),
        yaxis=dict(tickformat=".0%", range=[0,1]),
        legend=dict(orientation="h", y=-0.3),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)"
    )
    st.plotly_chart(fig_alloc, use_container_width=True)

    # 누적 수익률 차트
    fig_bt = go.Figure()
    fig_bt.add_trace(go.Scatter(x=df_bt.index, y=df_bt["strategy_cum"], name="레짐 전략",
                                fill="tozeroy", line=dict(color="#27AE60",width=2),
                                fillcolor="rgba(39,174,96,0.12)"))
    if "kospi_cum" in df_bt.columns:
        fig_bt.add_trace(go.Scatter(x=df_bt.index, y=df_bt["kospi_cum"], name="KOSPI B&H",
                                    line=dict(color="#888",width=1.5,dash="dash")))
    fig_bt.add_hline(y=100, line_dash="dot", line_color="gray", opacity=0.5)
    fig_bt.update_layout(title="누적 수익률 (기준=100)", height=320,
        margin=dict(t=40,b=20,l=0,r=0),
        legend=dict(orientation="h",y=-0.25),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_bt, use_container_width=True)
else:
    st.info("백테스트 데이터 없음 — STEP 4를 먼저 실행하세요")

st.divider()

# ── 원시 데이터 ───────────────────────────────────────────────────
with st.expander("📋 원시 데이터"):
    n = st.slider("최근 N개월", 6, 60, 24)
    cols = [c for c in ["regime_name","monetary_score","economic_score",
            "BASE_RATE","CD_91D","KTB_3Y","KTB_10Y","TERM_SPREAD",
            "CPI_YOY","GDP_GROWTH","M2_YOY","KOSPI"] if c in df_r.columns]
    st.dataframe(df_r[cols].tail(n).sort_index(ascending=False).round(2), use_container_width=True)

with st.sidebar:
    st.header("⚙️ 설정")
    for r, m in REGIME_META.items():
        st.markdown(f"{m["emoji"]} **{m["name"]}**: {m["cond"]}")
    if st.button("🔄 새로고침"):
        st.cache_data.clear(); st.rerun()
