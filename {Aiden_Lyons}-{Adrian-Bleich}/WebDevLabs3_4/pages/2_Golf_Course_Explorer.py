# Lab 3: API data page
# TODO: Rename this file to fit your page. Keep the number at the front, since it sets the
#       page's order in the sidebar (for example, 2_Pokedex.py).
#
# This page shows data from your API, processed with your own Python code. No AI on this page.
# It should have:
#   - at least 2 meaningful user inputs (for example st.selectbox, st.text_input, st.slider)
#   - at least 2 dynamic visuals that change based on the user's input: charts, displays of
#     images, or other visualizations (see the example website for examples!)


import requests
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Golf Course Explorer", layout="wide")
st.title("⛳ Golf Course Explorer")

default_key = st.secrets.get("GOLFCORE_API_KEY", "")
api_key = st.sidebar.text_input("GolfCore API key", type="password", value=default_key)
if not api_key:
    st.info("Enter your GolfCore API key in the sidebar to get started.")
    st.stop()

BASE_URL = "https://api.golfcore.org/v1"
HEADERS = {"Authorization": f"Bearer {api_key}"}


@st.cache_data(ttl=3600)
def search_courses(query):
    resp = requests.get(
        f"{BASE_URL}/courses",
        params={"q": query, "limit": 25},
        headers=HEADERS,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, list) else data.get("courses", [])


@st.cache_data(ttl=3600)
def get_course_details(slug):
    resp = requests.get(f"{BASE_URL}/courses/{slug}", headers=HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    return data.get("course", data)


def format_course_name(course):
    name = course.get("name", "Unknown Course")
    city = course.get("city", "")
    state = course.get("region") or course.get("state") or ""
    location = ", ".join(part for part in [city, state] if part)
    return f"{name} ({location})" if location else name


col1, col2 = st.columns([1, 2])
with col1:
    query = st.text_input("Search for a course", value="Pebble Beach")

if not query:
    st.stop()

try:
    courses = search_courses(query)
except requests.RequestException as e:
    st.error(f"Could not fetch courses: {e}")
    st.stop()

if not courses:
    st.warning("No courses matched your search.")
    st.stop()

with col2:
    selected_course = st.selectbox("Select a course", courses, format_func=format_course_name)

slug = selected_course.get("slug") or selected_course.get("id")
try:
    course = get_course_details(slug)
except requests.RequestException as e:
    st.error(f"Could not load course details: {e}")
    st.stop()

tee_summary = []
holes_by_tee = {}

for layout in course.get("layouts", []):
    layout_name = layout.get("name", "Main")
    for tee in layout.get("tees", []):
        tee_label = f"{layout_name} - {tee.get('name', 'Tee')} ({tee.get('gender', '?')})"
        tee_summary.append({
            "Tee": tee_label,
            "Yards": tee.get("yards"),
            "Rating": tee.get("rating"),
            "Slope": tee.get("slope"),
        })

        rows = []
        for hole in tee.get("holes", []):
            rows.append({
                "Hole": hole.get("position"),
                "Par": hole.get("par"),
                "Yards": hole.get("yards"),
                "Handicap": hole.get("stroke_index"),
            })

        df = pd.DataFrame(rows)
        if not df.empty and df["Hole"].notna().all() and df["Par"].notna().all():
            holes_by_tee[tee_label] = df

if not holes_by_tee:
    st.warning("Hole-by-hole data isn't available for this course. Try another one!")
    st.stop()

chosen_tee = st.selectbox("Choose tee set", list(holes_by_tee.keys()))
hole_filter = st.radio("Holes to view", ["All 18", "Front 9", "Back 9"], horizontal=True)

holes = holes_by_tee[chosen_tee].copy()
if hole_filter == "Front 9":
    holes = holes[holes["Hole"] <= 9]
elif hole_filter == "Back 9":
    holes = holes[holes["Hole"] > 9]

holes["Par Label"] = "Par " + holes["Par"].astype(int).astype(str)

m1, m2, m3 = st.columns(3)
m1.metric("Holes", len(holes))
m2.metric("Total Par", int(holes["Par"].sum()))
if holes["Yards"].notna().any():
    m3.metric("Total Yardage", f"{int(holes['Yards'].sum()):,} yds")

left, right = st.columns(2)

if holes["Yards"].notna().any():
    fig_yards = px.bar(
        holes,
        x="Hole",
        y="Yards",
        color="Par Label",
        title=f"Yardage per Hole ({chosen_tee})",
        hover_data=["Par", "Handicap"],
    )
    fig_yards.update_xaxes(dtick=1)
    left.plotly_chart(fig_yards, use_container_width=True)

if holes["Handicap"].notna().any() and holes["Yards"].notna().any():
    fig_diff = px.scatter(
        holes,
        x="Yards",
        y="Handicap",
        color="Par Label",
        text="Hole",
        title="Hole Difficulty vs. Length (1 = Hardest)",
    )
    fig_diff.update_traces(textposition="top center", marker_size=11)
    fig_diff.update_yaxes(autorange="reversed")
    right.plotly_chart(fig_diff, use_container_width=True)

summary_df = pd.DataFrame(tee_summary).dropna(subset=["Slope", "Rating"])
if len(summary_df) > 1:
    fig_slope = px.bar(
        summary_df,
        x="Tee",
        y="Slope",
        color="Rating",
        title="Course Slope & Rating by Tee",
    )
    st.plotly_chart(fig_slope, use_container_width=True)

st.subheader("Scorecard")
st.dataframe(holes[["Hole", "Par", "Yards", "Handicap"]], hide_index=True, use_container_width=True)
st.caption("Course data provided by GolfCore.")
