import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Nassau Candy Shipping Dashboard", layout="wide")

# ---------------- LOAD DATA ----------------
@st.cache_data
def load_data():
    df = pd.read_csv("nassau_cleaned.csv")
    df["Order Date"] = pd.to_datetime(df["Order Date"], errors="coerce")
    df["Ship Date"] = pd.to_datetime(df["Ship Date"], errors="coerce")
    df = df.rename(columns={"Sum of Normalized Lead Time": "Normalized Lead Time"})
    return df

df = load_data()

st.title("Nassau Candy — Factory-to-Customer Shipping Efficiency")

# ---------------- SIDEBAR FILTERS ----------------
st.sidebar.header("Filters")

min_date = df["Order Date"].min()
max_date = df["Order Date"].max()
date_range = st.sidebar.date_input("Order Date Range", [min_date, max_date])

regions = st.sidebar.multiselect("Region", options=sorted(df["Region"].dropna().unique()))
states = st.sidebar.multiselect("State/Province", options=sorted(df["State/Province"].dropna().unique()))
ship_modes = st.sidebar.multiselect("Ship Mode", options=sorted(df["Ship Mode"].dropna().unique()))

max_lead = int(df["Normalized Lead Time"].max())
lead_threshold = st.sidebar.slider("Max Lead Time (days)", 0, max_lead, max_lead)

# Apply filters
filtered = df.copy()
if len(date_range) == 2:
    filtered = filtered[(filtered["Order Date"] >= pd.to_datetime(date_range[0])) &
                         (filtered["Order Date"] <= pd.to_datetime(date_range[1]))]
if regions:
    filtered = filtered[filtered["Region"].isin(regions)]
if states:
    filtered = filtered[filtered["State/Province"].isin(states)]
if ship_modes:
    filtered = filtered[filtered["Ship Mode"].isin(ship_modes)]
filtered = filtered[filtered["Normalized Lead Time"] <= lead_threshold]

st.sidebar.markdown(f"**Showing {len(filtered):,} of {len(df):,} shipments**")

# ---------------- KPI ROW ----------------
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Shipments", f"{len(filtered):,}")
col2.metric("Avg Lead Time (days)", f"{filtered['Normalized Lead Time'].mean():.2f}" if len(filtered) else "N/A")
col3.metric("Unique Routes", filtered["Route (State)"].nunique())
col4.metric("Ship Modes", filtered["Ship Mode"].nunique())

st.divider()

if len(filtered) == 0:
    st.warning("No shipments match the current filters. Try widening your selection.")
    st.stop()

# ---------------- MODULE 1: ROUTE EFFICIENCY OVERVIEW ----------------
st.subheader("Route Efficiency Overview")

route_summary = filtered.groupby("Route (State)").agg(
    Total_Shipments=("Order ID", "count"),
    Avg_Lead_Time=("Normalized Lead Time", "mean"),
    StdDev=("Normalized Lead Time", "std")
).reset_index()
route_summary["StdDev"] = route_summary["StdDev"].fillna(0)
route_summary = route_summary.sort_values("Avg_Lead_Time")

min_shipments = st.slider("Minimum shipments for leaderboard reliability", 1, 100, 20)
reliable_routes = route_summary[route_summary["Total_Shipments"] >= min_shipments]

col_a, col_b = st.columns(2)
with col_a:
    st.markdown("**Top 10 Most Efficient Routes**")
    if len(reliable_routes):
        st.dataframe(reliable_routes.head(10).round(2), use_container_width=True, hide_index=True)
    else:
        st.info("No routes meet the minimum shipment threshold.")
with col_b:
    st.markdown("**Bottom 10 Least Efficient Routes**")
    if len(reliable_routes):
        st.dataframe(reliable_routes.tail(10).sort_values("Avg_Lead_Time", ascending=False).round(2),
                     use_container_width=True, hide_index=True)
    else:
        st.info("No routes meet the minimum shipment threshold.")

st.divider()

# ---------------- MODULE 2: GEOGRAPHIC SHIPPING MAP ----------------
st.subheader("Geographic Shipping Map (US states)")

us_state_abbrev = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'District of Columbia': 'DC',
    'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL',
    'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA',
    'Maine': 'ME', 'Maryland': 'MD', 'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN',
    'Mississippi': 'MS', 'Missouri': 'MO', 'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV',
    'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY',
    'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK', 'Oregon': 'OR',
    'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC', 'South Dakota': 'SD',
    'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA',
    'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY'
}

state_summary = filtered.groupby("State/Province").agg(
    Avg_Lead_Time=("Normalized Lead Time", "mean"),
    Total_Shipments=("Order ID", "count")
).reset_index()
state_summary["Abbrev"] = state_summary["State/Province"].map(us_state_abbrev)
us_only = state_summary.dropna(subset=["Abbrev"])

if len(us_only):
    fig_map = px.choropleth(
        us_only,
        locations="Abbrev",
        locationmode="USA-states",
        color="Avg_Lead_Time",
        scope="usa",
        color_continuous_scale="Reds",
        hover_name="State/Province",
        hover_data={"Total_Shipments": True, "Abbrev": False},
        title="Average Lead Time by State (darker = slower)"
    )
    st.plotly_chart(fig_map, use_container_width=True)
else:
    st.info("No US state data available for the current filters.")

non_us = state_summary[state_summary["Abbrev"].isna()]
if len(non_us):
    with st.expander(f"Non-US regions in current selection ({len(non_us)})"):
        st.dataframe(non_us[["State/Province", "Total_Shipments", "Avg_Lead_Time"]].round(2),
                     use_container_width=True, hide_index=True)

st.divider()

# ---------------- MODULE 2b: REGIONAL BOTTLENECK VISUALIZATION ----------------
st.subheader("Regional Bottleneck Visualization")
st.caption("Routes in the upper-right are the real bottlenecks: high shipment volume AND high average lead time.")

region_summary = filtered.groupby("Route (Region)").agg(
    Total_Shipments=("Order ID", "count"),
    Avg_Lead_Time=("Normalized Lead Time", "mean")
).reset_index()

overall_avg = filtered["Normalized Lead Time"].mean()
median_volume = region_summary["Total_Shipments"].median()

def flag_bottleneck(row):
    if row["Avg_Lead_Time"] > overall_avg and row["Total_Shipments"] > median_volume:
        return "Bottleneck (high volume + slow)"
    elif row["Avg_Lead_Time"] > overall_avg:
        return "Slow (low volume)"
    else:
        return "Healthy"

region_summary["Status"] = region_summary.apply(flag_bottleneck, axis=1)

fig_region = px.scatter(
    region_summary, x="Total_Shipments", y="Avg_Lead_Time",
    color="Status", size="Total_Shipments", hover_name="Route (Region)",
    color_discrete_map={
        "Bottleneck (high volume + slow)": "#d62728",
        "Slow (low volume)": "#ff7f0e",
        "Healthy": "#2ca02c"
    },
    title="Factory → Region: Volume vs. Avg Lead Time"
)
fig_region.add_hline(y=overall_avg, line_dash="dot", annotation_text="Overall avg lead time")
st.plotly_chart(fig_region, use_container_width=True)

st.markdown("**Flagged bottleneck routes** (high volume, above-average lead time):")
bottlenecks = region_summary[region_summary["Status"] == "Bottleneck (high volume + slow)"] \
    .sort_values("Avg_Lead_Time", ascending=False)
if len(bottlenecks):
    st.dataframe(bottlenecks.round(2), use_container_width=True, hide_index=True)
else:
    st.info("No routes currently meet the bottleneck criteria for this filter selection.")

st.divider()

# ---------------- MODULE 3: SHIP MODE COMPARISON ----------------
st.subheader("Ship Mode Comparison")

mode_summary = filtered.groupby("Ship Mode").agg(
    Total_Shipments=("Order ID", "count"),
    Avg_Lead_Time=("Normalized Lead Time", "mean")
).reset_index().sort_values("Avg_Lead_Time")

fig_mode = px.bar(mode_summary, x="Ship Mode", y="Avg_Lead_Time",
                   title="Average Lead Time by Ship Mode", color="Ship Mode",
                   text_auto=".1f")
st.plotly_chart(fig_mode, use_container_width=True)

st.divider()

# ---------------- MODULE 4: ROUTE DRILL-DOWN ----------------
st.subheader("Route Drill-Down")

route_options = sorted(filtered["Route (State)"].unique())
selected_route = st.selectbox("Select a Route (State) to inspect", options=route_options)
route_detail = filtered[filtered["Route (State)"] == selected_route]

st.markdown(f"**Shipments for {selected_route}:** {len(route_detail)}")
st.dataframe(
    route_detail[["Order ID", "Order Date", "Ship Date", "Ship Mode", "Normalized Lead Time"]]
    .sort_values("Order Date"),
    use_container_width=True, hide_index=True
)

fig_timeline = px.scatter(route_detail, x="Order Date", y="Normalized Lead Time",
                           color="Ship Mode", title=f"Shipment Timeline — {selected_route}")
st.plotly_chart(fig_timeline, use_container_width=True)
