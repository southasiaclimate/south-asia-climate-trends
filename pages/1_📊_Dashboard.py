"""
Dashboard page — Climate Trend Visualizer (dark "weather-station" look)
-----------------------------------------------------------------------
Search any city, pull decades of historical daily weather (free, no API
key) from Open-Meteo's Archive API, and visualize long-term climate trends:
  - KPI tiles: warming rate, precipitation trend, record years, heat days
  - Annual temperature, annual precipitation, extreme-heat days, rain days
  - Seasonal / monsoon breakdown in tabs

This page picks up a city automatically if it was passed in the URL
(?city=...) or searched on the Home page, otherwise defaults to Rawalpindi.
"""

import sys
import os
import streamlit as st
import plotly.graph_objects as go
from datetime import date

# Allow importing utils.py from the project root (one level up from pages/)
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import geocode_city, fetch_historical_weather, trend_line, assign_season

st.set_page_config(page_title="Climate Trend Visualizer", page_icon="📈", layout="wide")

# ---------------------------------------------------------------
# Palette (one place to tweak the whole look)
# ---------------------------------------------------------------
C_AMBER = "#F5A524"   # temperature / hottest
C_SLATE = "#CBD5E1"   # neutral
C_TEAL = "#2DD4BF"    # trend lines (temperature)
C_INDIGO = "#6366F1"  # precipitation
C_ROSE = "#F43F5E"    # extreme heat
C_SKY = "#38BDF8"     # rain days
C_GRID = "rgba(255,255,255,0.07)"

# ---------------------------------------------------------------
# Global styling
# ---------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"], .stApp { font-family: 'Inter', sans-serif; }

    /* App background */
    [data-testid="stAppViewContainer"] {
        background: radial-gradient(1200px 600px at 20% -10%, #14233f 0%, #0b1220 55%, #080d18 100%);
        color: #E6EDF7;
    }
    [data-testid="stHeader"] { background: transparent; }
    .block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1200px; }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: #0d1526;
        border-right: 1px solid rgba(255,255,255,0.07);
    }
    [data-testid="stSidebar"] * { color: #CBD5E1; }
    [data-testid="stSidebar"] h1 { font-size: 1.15rem; color: #F1F5F9; }
    /* Inputs (covers both older baseweb and newer react-aria Streamlit builds) */
    [data-testid="stSidebar"] [data-baseweb="input"],
    [data-testid="stSidebar"] [data-baseweb="select"] > div,
    [data-testid="stSidebar"] [data-baseweb="base-input"],
    [data-testid="stSidebar"] [data-testid="stTextInputRootElement"],
    [data-testid="stSidebar"] [data-testid="stNumberInputContainer"],
    [data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"] {
        background: #111c33 !important;
        border: 1px solid rgba(255,255,255,0.12) !important;
        border-radius: 10px !important;
    }
    [data-testid="stSidebar"] input,
    [data-testid="stSidebar"] [data-baseweb="select"] div {
        color: #F1F5F9 !important;
        -webkit-text-fill-color: #F1F5F9 !important;
        background-color: transparent !important;
    }
    [data-testid="stSidebar"] [data-testid="stNumberInputContainer"] button { color: #CBD5E1 !important; }
    [data-testid="stSidebar"] svg { fill: #CBD5E1; }

    /* Top bar */
    .topbar {
        display: flex; align-items: center; justify-content: space-between;
        background: rgba(17,28,51,0.85);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 14px; padding: 0.9rem 1.2rem; margin-bottom: 1.1rem;
    }
    .topbar .brand { display: flex; align-items: center; gap: 0.8rem; }
    .topbar .logo {
        width: 38px; height: 38px; border-radius: 10px; display: grid; place-items: center;
        background: linear-gradient(135deg, #3B82F6, #2563EB); font-size: 1.15rem;
    }
    .topbar .t1 { font-weight: 700; font-size: 1.02rem; color: #F8FAFC; line-height: 1.2; }
    .topbar .t2 { font-size: 0.78rem; color: #8A9BB5; }
    .pill {
        font-size: 0.74rem; font-weight: 600; letter-spacing: 0.02em;
        padding: 0.35rem 0.8rem; border-radius: 999px;
        background: #1D4ED8; color: #fff;
    }
    .pill.ghost { background: rgba(255,255,255,0.06); color: #CBD5E1; border: 1px solid rgba(255,255,255,0.10); }

    /* Page heading */
    .page-title { font-size: 1.9rem; font-weight: 700; color: #F8FAFC; margin: 0.4rem 0 0.1rem 0; }
    .page-sub { color: #8A9BB5; font-size: 0.9rem; margin-bottom: 1.0rem; }

    /* KPI tiles */
    .kpi {
        background: rgba(17,28,51,0.85);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 14px; padding: 0.95rem 0.6rem 0.9rem 0.6rem; text-align: center; height: 100%;
    }
    .kpi .lab { font-size: 0.72rem; color: #8A9BB5; margin-bottom: 0.35rem; }
    .kpi .val { font-size: 1.55rem; font-weight: 700; line-height: 1.15; }
    .kpi .sub { font-size: 0.7rem; color: #6F819E; margin-top: 0.2rem; }

    /* Chart cards (bordered containers) */
    [class*="st-key-card"],
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(17,28,51,0.85);
        border: 1px solid rgba(255,255,255,0.08) !important;
        border-radius: 14px;
    }
    .card-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.2rem; }
    .card-title { font-weight: 600; font-size: 0.95rem; color: #F1F5F9; }
    .chip {
        font-size: 0.72rem; font-weight: 600; padding: 0.22rem 0.6rem; border-radius: 999px;
        background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10);
    }

    /* Section heading */
    .sec-title { font-size: 1.25rem; font-weight: 700; color: #F8FAFC; margin: 2rem 0 0.15rem 0; }
    .sec-sub { color: #8A9BB5; font-size: 0.85rem; margin-bottom: 0.8rem; }

    /* Tabs as pills (role-based selectors work on old and new Streamlit builds) */
    [data-testid="stTabs"] [role="tablist"] { gap: 0.4rem; border-bottom: none !important; box-shadow: none !important; }
    [data-testid="stTabs"] [role="tab"] {
        background: rgba(255,255,255,0.05) !important; border-radius: 999px !important;
        padding: 0.3rem 1rem !important; height: auto !important;
        border: 1px solid rgba(255,255,255,0.10) !important;
    }
    [data-testid="stTabs"] [role="tab"] p,
    [data-testid="stTabs"] [role="tab"] span { color: #9FB0C8 !important; font-size: 0.82rem; font-weight: 500; }
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
        background: #2563EB !important; border-color: #2563EB !important;
    }
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] p,
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] span { color: #FFFFFF !important; }
    [data-baseweb="tab-highlight"], [data-baseweb="tab-border"],
    [data-testid="stTabs"] .react-aria-SelectionIndicator { display: none !important; }
    [data-testid="stTabs"] [role="tablist"]::after { display: none !important; }

    /* Misc text */
    .stApp p, .stApp label, .stApp span { color: inherit; }
    a { color: #7DB4FF; }
    hr { border-color: rgba(255,255,255,0.08); }
    .footnote { color: #6F819E; font-size: 0.8rem; margin-top: 1.5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------

def style_fig(fig, height=300):
    """Apply the dark card look to any plotly figure."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        font=dict(family="Inter, sans-serif", color="#9FB0C8", size=11),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5, font=dict(size=11)),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#0d1526", font_size=12),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, tickformat="d", linecolor=C_GRID)
    fig.update_yaxes(gridcolor=C_GRID, zeroline=False)
    return fig


def card_head(title, chip_text=None, chip_color="#CBD5E1"):
    chip = f'<span class="chip" style="color:{chip_color}">{chip_text}</span>' if chip_text else ""
    st.markdown(
        f'<div class="card-head"><span class="card-title">{title}</span>{chip}</div>',
        unsafe_allow_html=True,
    )


def kpi(col, label, value, color, sub=""):
    col.markdown(
        f'<div class="kpi"><div class="lab">{label}</div>'
        f'<div class="val" style="color:{color}">{value}</div>'
        f'<div class="sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------
# Sidebar controls
# ---------------------------------------------------------------

# If a city was passed via URL (?city=...), it takes priority — this lets
# external pages (like the GitHub Pages landing page) link directly to a
# specific city. Otherwise, fall back to the in-app Home page search bar.
query_city = st.query_params.get("city")
default_city = query_city or st.session_state.get("selected_city", "Rawalpindi")

st.sidebar.title("🌍 Climate Trend Settings")
city_input = st.sidebar.text_input("Search a city", default_city)
end_year_default = date.today().year - 1
start_year = st.sidebar.number_input("Start year", min_value=1950, max_value=end_year_default, value=1995)
end_year = st.sidebar.number_input("End year", min_value=1951, max_value=end_year_default, value=end_year_default)
heat_threshold = st.sidebar.slider("Extreme heat threshold (°C, daily max)", 30, 50, 40)
season_scheme = st.sidebar.radio(
    "Seasonal scheme",
    ["South Asia Monsoon", "Generic 4-season"],
    help="South Asia Monsoon uses the Pakistan/India Met Dept calendar: "
         "Winter (Dec–Feb), Pre-Monsoon (Mar–May), Monsoon (Jun–Sep), Post-Monsoon (Oct–Nov)."
)

# ---------------------------------------------------------------
# Geocode + fetch
# ---------------------------------------------------------------

if city_input:
    matches = geocode_city(city_input)
    if not matches:
        st.warning("No location found. Try a different spelling or a nearby major city.")
        st.stop()

    options = {f"{m['name']}, {m.get('admin1', '')}, {m['country']}": m for m in matches}
    choice = st.sidebar.selectbox("Confirm location", list(options.keys()))
    place = options[choice]
    lat, lon = place["latitude"], place["longitude"]

    with st.spinner(f"Fetching {start_year}–{end_year} data for {choice}..."):
        df = fetch_historical_weather(lat, lon, int(start_year), int(end_year))

    # ---------------------------------------------------------------
    # Aggregate to yearly stats
    # ---------------------------------------------------------------
    df["rain_day"] = df["precipitation_sum"] >= 1.0   # a "rain day" = at least 1 mm

    yearly = df.groupby("year").agg(
        mean_temp=("temperature_2m_mean", "mean"),
        total_precip=("precipitation_sum", "sum"),
        extreme_heat_days=("temperature_2m_max", lambda s: (s >= heat_threshold).sum()),
        rain_days=("rain_day", "sum"),
    ).reset_index()

    years = yearly["year"].values.astype(float)
    temp_trend, temp_slope = trend_line(years, yearly["mean_temp"].values)
    precip_trend, precip_slope = trend_line(years, yearly["total_precip"].values)

    # ---------------------------------------------------------------
    # Top bar + page heading
    # ---------------------------------------------------------------
    st.markdown(
        f"""
        <div class="topbar">
          <div class="brand">
            <div class="logo">📈</div>
            <div><div class="t1">Climate Trend Visualizer</div>
                 <div class="t2">{choice}</div></div>
          </div>
          <div><span class="pill ghost">Open-Meteo · ERA5</span>&nbsp;
               <span class="pill">{int(start_year)}–{int(end_year)}</span></div>
        </div>
        <div class="page-title">Climate Trends</div>
        <div class="page-sub">Long-term temperature, rainfall and heat for {choice}. Data for {int(start_year)}–{int(end_year)}.</div>
        """,
        unsafe_allow_html=True,
    )

    # ---------------------------------------------------------------
    # KPI tiles
    # ---------------------------------------------------------------
    hot_row = yearly.loc[yearly["mean_temp"].idxmax()]
    wet_row = yearly.loc[yearly["total_precip"].idxmax()]
    rec_idx = df["temperature_2m_max"].idxmax()
    rec_val = df.loc[rec_idx, "temperature_2m_max"]
    rec_year = int(df.loc[rec_idx, "year"])

    k = st.columns(6)
    kpi(k[0], "Warming rate",
        f"{temp_slope*10:+.2f} °C" if temp_slope is not None else "—", C_AMBER, "per decade")
    kpi(k[1], "Precipitation trend",
        f"{precip_slope*10:+.1f} mm" if precip_slope is not None else "—", C_INDIGO, "per decade")
    kpi(k[2], "Warmest year", f"{int(hot_row['year'])}", "#F1F5F9", f"{hot_row['mean_temp']:.1f} °C mean")
    kpi(k[3], "Wettest year", f"{int(wet_row['year'])}", C_SKY, f"{wet_row['total_precip']:.0f} mm")
    kpi(k[4], "Record daily max", f"{rec_val:.1f} °C", C_ROSE, f"in {rec_year}")
    kpi(k[5], f"Days ≥ {heat_threshold}°C / yr", f"{yearly['extreme_heat_days'].mean():.1f}", C_AMBER, "average")

    st.markdown("<div style='height:0.9rem'></div>", unsafe_allow_html=True)

    # ---------------------------------------------------------------
    # Row 1: temperature + precipitation
    # ---------------------------------------------------------------
    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True, key="card_temp"):
            card_head("Temperature",
                      f"{temp_slope*10:+.2f} °C / decade" if temp_slope is not None else None, C_AMBER)
            fig1 = go.Figure()
            fig1.add_trace(go.Scatter(x=yearly["year"], y=yearly["mean_temp"], name="Annual mean",
                                      mode="lines+markers", line=dict(color=C_AMBER, width=2.2),
                                      marker=dict(size=4)))
            if temp_trend is not None:
                fig1.add_trace(go.Scatter(x=yearly["year"], y=temp_trend, name="Trend",
                                          mode="lines", line=dict(color=C_TEAL, width=2, dash="dash")))
            fig1.update_yaxes(title_text="°C")
            st.plotly_chart(style_fig(fig1, 320), use_container_width=True, theme=None)

    with col2:
        with st.container(border=True, key="card_precip"):
            card_head("Annual precipitation",
                      f"{precip_slope*10:+.1f} mm / decade" if precip_slope is not None else None, C_INDIGO)
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(x=yearly["year"], y=yearly["total_precip"], name="Annual precipitation",
                                  marker_color=C_INDIGO))
            if precip_trend is not None:
                fig2.add_trace(go.Scatter(x=yearly["year"], y=precip_trend, name="Trend",
                                          mode="lines", line=dict(color=C_AMBER, width=2, dash="dash")))
            fig2.update_yaxes(title_text="mm")
            st.plotly_chart(style_fig(fig2, 320), use_container_width=True, theme=None)

    # ---------------------------------------------------------------
    # Row 2: extreme heat days + rain days
    # ---------------------------------------------------------------
    col3, col4 = st.columns(2)

    with col3:
        with st.container(border=True, key="card_heat"):
            card_head(f"🔥 Days per year with max temp ≥ {heat_threshold}°C")
            fig3 = go.Figure()
            fig3.add_trace(go.Bar(x=yearly["year"], y=yearly["extreme_heat_days"], name="Extreme heat days",
                                  marker_color=C_ROSE))
            fig3.update_yaxes(title_text="Days")
            st.plotly_chart(style_fig(fig3, 300), use_container_width=True, theme=None)

    with col4:
        with st.container(border=True, key="card_rain"):
            card_head("🌧️ Rain days per year (≥ 1 mm)")
            fig4 = go.Figure()
            fig4.add_trace(go.Bar(x=yearly["year"], y=yearly["rain_days"], name="Rain days",
                                  marker_color=C_SKY))
            fig4.update_yaxes(title_text="Days")
            st.plotly_chart(style_fig(fig4, 300), use_container_width=True, theme=None)

    # ---------------------------------------------------------------
    # Seasonal / monsoon breakdown — the differentiator vs. generic weather sites
    # ---------------------------------------------------------------
    st.markdown(
        '<div class="sec-title">🌦️ Seasonal &amp; Monsoon Trend Breakdown</div>'
        '<div class="sec-sub">How each season has shifted over time — the kind of local, '
        "long-horizon insight most weather sites don't show.</div>",
        unsafe_allow_html=True,
    )

    df["month"] = df["time"].dt.month
    df["season"] = df["month"].apply(lambda m: assign_season(m, season_scheme))

    season_order = (
        ["Winter (Dec-Feb)", "Pre-Monsoon / Hot (Mar-May)", "Monsoon (Jun-Sep)", "Post-Monsoon (Oct-Nov)"]
        if season_scheme == "South Asia Monsoon"
        else ["Winter (Dec-Feb)", "Spring (Mar-May)", "Summer (Jun-Aug)", "Autumn (Sep-Nov)"]
    )

    seasonal_yearly = df.groupby(["year", "season"]).agg(
        mean_temp=("temperature_2m_mean", "mean"),
        total_precip=("precipitation_sum", "sum"),
    ).reset_index()

    tab_labels = st.tabs(season_order)
    for idx, (season_name, tab) in enumerate(zip(season_order, tab_labels)):
        with tab:
            season_df = seasonal_yearly[seasonal_yearly["season"] == season_name].sort_values("year")
            if season_df.empty:
                st.info("No data available for this season in the selected range.")
                continue

            s_years = season_df["year"].values.astype(float)
            c1, c2 = st.columns(2)

            with c1:
                s_temp_trend, s_temp_slope = trend_line(s_years, season_df["mean_temp"].values)
                with st.container(border=True, key=f"card_s_temp_{idx}"):
                    card_head(f"{season_name} — Mean temperature",
                              f"{s_temp_slope*10:+.2f} °C / decade" if s_temp_slope is not None else None, C_AMBER)
                    fig_s1 = go.Figure()
                    fig_s1.add_trace(go.Scatter(x=season_df["year"], y=season_df["mean_temp"], name="Mean temp",
                                                mode="lines+markers",
                                                line=dict(color=C_AMBER, width=2.2),
                                                marker=dict(size=4)))
                    if s_temp_trend is not None:
                        fig_s1.add_trace(go.Scatter(x=season_df["year"], y=s_temp_trend, name="Trend",
                                                    mode="lines", line=dict(color=C_TEAL, width=2, dash="dash")))
                    fig_s1.update_yaxes(title_text="°C")
                    st.plotly_chart(style_fig(fig_s1, 300), use_container_width=True, theme=None)

            with c2:
                s_precip_trend, s_precip_slope = trend_line(s_years, season_df["total_precip"].values)
                with st.container(border=True, key=f"card_s_precip_{idx}"):
                    card_head(f"{season_name} — Total precipitation",
                              f"{s_precip_slope*10:+.1f} mm / decade" if s_precip_slope is not None else None,
                              C_INDIGO)
                    fig_s2 = go.Figure()
                    fig_s2.add_trace(go.Bar(x=season_df["year"], y=season_df["total_precip"], name="Total precip",
                                            marker_color=C_INDIGO))
                    if s_precip_trend is not None:
                        fig_s2.add_trace(go.Scatter(x=season_df["year"], y=s_precip_trend, name="Trend",
                                                    mode="lines", line=dict(color=C_AMBER, width=2, dash="dash")))
                    fig_s2.update_yaxes(title_text="mm")
                    st.plotly_chart(style_fig(fig_s2, 300), use_container_width=True, theme=None)

    st.markdown(
        '<div class="footnote"><strong>Data source:</strong> '
        '<a href="https://open-meteo.com/" target="_blank">Open-Meteo Historical Weather API</a> '
        "(ERA5/ERA5-Land reanalysis). Free for non-commercial and most commercial use — "
        "check their license before heavy production traffic.</div>",
        unsafe_allow_html=True,
    )
else:
    st.info("Enter a city name in the sidebar to get started.")
