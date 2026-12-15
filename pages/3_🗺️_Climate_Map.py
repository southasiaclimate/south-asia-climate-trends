"""
Climate Map page
----------------
Two views:

1. Climate maps (ERA5 grid)  - filled maps of average temperature and average
   precipitation across South Asia (annual and four seasons, 1995-2025). The map
   images are pre-drawn by build_climate_maps.py and stored in the repo's maps/
   folder, so this view loads instantly.
2. City trends  - the original view: every published city as a bubble, colored and
   sized by its 30-year warming rate or precipitation trend. Reuses the same
   fetch/trend utilities as the Dashboard page, so the numbers match the city
   reports. Each city's data is fetched once and cached (see
   utils.fetch_historical_weather), so this view is slow only on the first load
   after a cache reset.
"""

import sys
import os
import time
from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import fetch_historical_weather, trend_line

st.set_page_config(page_title="Climate Map", page_icon="🗺️", layout="wide")

# Streamlit replaced use_container_width=True with width="stretch"; support both.
import inspect
_STRETCH = (
    {"width": "stretch"} if "width" in inspect.signature(st.link_button).parameters
    else {"use_container_width": True}
)

BASE_URL = "https://southasiaclimate.github.io/south-asia-climate-trends/"

# Coordinates + published article for every city currently in the series.
# Add a new row here whenever a new city report goes live — the map
# picks it up automatically, no other code changes needed.
# Coordinates + published article for every city currently in the series.
# Stored as tuples (not dicts) so this can be passed straight into a
# @st.cache_data function, which requires hashable arguments.
# Add a new row here whenever a new city report goes live — the map
# picks it up automatically, no other code changes needed.
# Format: (city, country, lat, lon, article_filename)
CITIES = (
    ("Karachi",   "Pakistan",   24.8607, 67.0011, "karachi-warming-trend.html"),
    ("Delhi",     "India",      28.6139, 77.2090, "delhi-warming-trend.html"),
    ("Dhaka",     "Bangladesh", 23.8103, 90.4125, "dhaka-warming-trend.html"),
    ("Colombo",   "Sri Lanka",  6.9271,  79.8612, "colombo-warming-trend.html"),
    ("Kathmandu", "Nepal",      27.7172, 85.3240, "kathmandu-warming-trend.html"),
    ("Lahore",    "Pakistan",   31.5497, 74.3436, "lahore-warming-trend.html"),
    ("Islamabad", "Pakistan",   33.6844, 73.0479, "islamabad-warming-trend.html"),
    ("Mumbai",    "India",      19.0760, 72.8777, "mumbai-climate-trends.html"),
)

START_YEAR = 1996
END_YEAR = date.today().year - 1


@st.cache_data(show_spinner=False, ttl=86400)
def build_city_trends(cities, start_year, end_year):
    """Fetch + compute annual warming rate and precip trend for every city.
    Cached for a day so re-running the app doesn't re-hit the API for
    cities that haven't changed. `cities` must be a tuple of tuples
    (city, country, lat, lon, url) — kept hashable for st.cache_data.

    Fetches sequentially with a small delay and a retry, since hitting
    Open-Meteo's archive API back-to-back for 8 cities in a row can trip
    rate limiting or a slow-response timeout partway through the loop.
    Returns (dataframe, list_of_(city, error_message)_for_any_failures)
    so failures are visible in the UI instead of silently dropped.
    """
    rows = []
    failures = []
    for i, (city, country, lat, lon, url) in enumerate(cities):
        if i > 0:
            time.sleep(1.0)  # be polite to the free API, avoid rate-limit cutoffs

        df = None
        last_error = None
        for attempt in range(2):  # one retry on transient failures
            try:
                df = fetch_historical_weather(lat, lon, start_year, end_year)
                break
            except Exception as e:
                last_error = e
                if attempt == 0:
                    time.sleep(2.0)

        if df is None:
            failures.append((city, str(last_error)))
            continue

        yearly = df.groupby("year").agg(
            mean_temp=("temperature_2m_mean", "mean"),
            total_precip=("precipitation_sum", "sum"),
        ).reset_index()
        years = yearly["year"].values.astype(float)

        _, temp_slope = trend_line(years, yearly["mean_temp"].values)
        _, precip_slope = trend_line(years, yearly["total_precip"].values)

        rows.append({
            "City": city,
            "Country": country,
            "lat": lat,
            "lon": lon,
            "url": BASE_URL + url,
            "Warming rate (°C/decade)": round(temp_slope * 10, 2) if temp_slope is not None else None,
            "Precip trend (mm/decade)": round(precip_slope * 10, 1) if precip_slope is not None else None,
            "Latest annual mean temp (°C)": round(yearly["mean_temp"].iloc[-1], 1),
            "Latest annual precip (mm)": round(yearly["total_precip"].iloc[-1]),
        })
    return pd.DataFrame(rows), failures


# ---------------------------------------------------------------------------
# View 1: gridded ERA5 climate maps
# ---------------------------------------------------------------------------
MAPS_DIR = Path(__file__).resolve().parents[1] / "maps"
PERIOD_LABELS = {
    "annual": "Annual",
    "winter": "Winter (Dec\u2013Feb)",
    "pre_monsoon": "Pre-Monsoon (Mar\u2013May)",
    "monsoon": "Monsoon (Jun\u2013Sep)",
    "post_monsoon": "Post-Monsoon (Oct\u2013Nov)",
}


def render_grid_maps():
    st.caption(
        "Average conditions across South Asia, 1995\u20132025, from ERA5 reanalysis on a 0.25\u00b0 grid "
        "(about 25 km). The same dataset behind every city report on this site."
    )

    c1, c2 = st.columns([2, 3])
    with c1:
        choice = st.radio("Map", ["Temperature", "Precipitation", "Both side by side"], horizontal=True)
    with c2:
        period = st.radio("Period", list(PERIOD_LABELS), format_func=PERIOD_LABELS.get, horizontal=True)

    keys = {"Temperature": ["temperature"], "Precipitation": ["precipitation"],
            "Both side by side": ["temperature", "precipitation"]}[choice]
    paths = [MAPS_DIR / f"{k}_{period}.png" for k in keys]

    if not all(p.exists() for p in paths):
        st.info(
            "The map images are not in the repository yet. Run `build_climate_maps.py` on your computer "
            "and upload the generated `maps` folder to the root of the repo (next to `Home.py`)."
        )
        return

    cols = st.columns(len(paths))
    for col, p, k in zip(cols, paths, keys):
        with col:
            st.image(str(p), **_STRETCH)
            st.download_button(
                f"Download {k} map (PNG)", data=p.read_bytes(), file_name=p.name,
                mime="image/png", key=f"dl_{k}_{period}", **_STRETCH,
            )

    with st.expander("How to read these maps"):
        st.markdown(
            "- **Temperature** is the 2 m air temperature averaged over 1995\u20132025 (\u00b0C). "
            "**Precipitation** is the average total for the period (mm): a full year for *Annual*, or the "
            "season's total for the seasonal maps.\n"
            "- Seasons follow the standard South Asian convention used across the site: Winter (Dec\u2013Feb), "
            "Pre-Monsoon (Mar\u2013May), Monsoon (Jun\u2013Sep), Post-Monsoon (Oct\u2013Nov).\n"
            "- Each grid cell is about 25 km across, so narrow mountain valleys, small islands and city "
            "centres are smoothed. Mountain areas are the least certain.\n"
            "- Ocean is left blank on purpose. Country outlines are from Natural Earth, shown for reference "
            "only, and do not express a position on any boundary.\n"
            "- Dots mark the locations used in the city reports."
        )
    st.markdown(
        "**Data source:** [ERA5 monthly means](https://cds.climate.copernicus.eu/datasets/"
        "reanalysis-era5-single-levels-monthly-means), ECMWF / Copernicus Climate Change Service. "
        "See [How We Get Our Climate Data](" + BASE_URL + "era5-ecmwf-data-methodology.html)."
    )


# ---------------------------------------------------------------------------
# View 2: city bubble map (original page)
# ---------------------------------------------------------------------------
def render_city_trends():
    """The original view: the 8 published cities as bubbles, sized/colored by trend."""
    metric = st.radio(
        "Color cities by",
        ["Warming rate (°C/decade)", "Precip trend (mm/decade)"],
        horizontal=True,
        help="Switches both the marker color and which metric drives marker size.",
    )
    color_scale = "RdYlBu_r" if "Warming" in metric else "BrBG"

    with st.spinner(f"Computing {START_YEAR}–{END_YEAR} trends for {len(CITIES)} cities... (first load can take a minute)"):
        df, failures = build_city_trends(CITIES, START_YEAR, END_YEAR)

    if failures:
        with st.expander(f"⚠️ {len(failures)} of {len(CITIES)} cities failed to load — click for details", expanded=False):
            for city, err in failures:
                st.write(f"**{city}:** {err}")
            st.caption(
                "Usually a transient rate-limit or timeout from the free Open-Meteo API. "
                "Try clicking below to clear the cache and reload."
            )
            if st.button("🔄 Clear cache and retry"):
                st.cache_data.clear()
                st.rerun()

    if df.empty:
        st.error("Couldn't fetch data for any city right now — the free API may be rate-limiting. Try the 'Clear cache and retry' button above in a moment.")
        return

    fig = px.scatter_geo(
        df,
        lat="lat",
        lon="lon",
        color=metric,
        size=df[metric].abs(),
        size_max=32,
        hover_name="City",
        hover_data={
            "lat": False,
            "lon": False,
            "Country": True,
            "Warming rate (°C/decade)": True,
            "Precip trend (mm/decade)": True,
            "Latest annual mean temp (°C)": True,
            "Latest annual precip (mm)": True,
        },
        color_continuous_scale=color_scale,
        scope="asia",
    )
    fig.update_geos(
        lataxis_range=[4, 38],
        lonaxis_range=[60, 95],
        showcountries=True,
        countrycolor="#B8B2A0",
        showland=True,
        landcolor="#F6F4EF",
        showocean=True,
        oceancolor="#DCE9EA",
        showlakes=False,
        coastlinecolor="#8A8A8A",
    )
    fig.update_layout(
        height=560,
        margin=dict(l=0, r=0, t=10, b=0),
        paper_bgcolor="#F6F4EF",
        font=dict(family="Inter, sans-serif", color="#1A1A1A"),
        coloraxis_colorbar=dict(title=metric.split(" (")[0]),
    )
    st.plotly_chart(fig, **_STRETCH)

    st.divider()
    st.subheader("City-by-city trend data")
    st.caption("Click through to any city's full report for the season-by-season breakdown.")

    display_df = df[[
        "City", "Country", "Warming rate (°C/decade)", "Precip trend (mm/decade)",
        "Latest annual mean temp (°C)", "Latest annual precip (mm)",
    ]].sort_values("Warming rate (°C/decade)", ascending=False).reset_index(drop=True)

    st.dataframe(display_df, **_STRETCH, hide_index=True)

    cols = st.columns(4)
    for i, row in df.sort_values("City").reset_index(drop=True).iterrows():
        with cols[i % 4]:
            st.link_button(f"{row['City']} report →", row["url"], **_STRETCH)

    st.divider()
    st.markdown(
        "**Data source:** [Open-Meteo Historical Weather API](https://open-meteo.com/) "
        f"(ERA5/ERA5-Land reanalysis), {START_YEAR}–{END_YEAR}. Trend rates are computed with the "
        "same linear regression used throughout this site — see the "
        "[South Asia climate trend report](https://southasiaclimate.github.io/south-asia-climate-trends/south-asia-climate-trend-report.html) "
        "for the narrative version of this comparison."
    )


# ---------------------------------------------------------------------------
st.title("\U0001F5FA\uFE0F South Asia Climate Map")
view = st.radio(
    "View", ["Climate maps (ERA5 grid)", "City trends"],
    horizontal=True, label_visibility="collapsed",
)
if view.startswith("Climate maps"):
    render_grid_maps()
else:
    st.caption(
        f"All {len(CITIES)} cities in this series, plotted by their {START_YEAR}\u2013{END_YEAR} "
        "trend \u2014 the same 30-year methodology used in every city report."
    )
    render_city_trends()

