import streamlit as st
import pandas as pd
import numpy as np
import networkx as nx
import re
from huggingface_hub import hf_hub_download

st.set_page_config(page_title="Delhi Metro Route Finder")
st.title("Delhi Metro Route Finder")
st.write("Find the shortest route between two metro stations.")

REPO = "selimyildirim18/MetroNetworkAnalysis"

def base_name(name):
    name = re.sub(r"\[?\s*Conn\s*:[^\]]*\]?", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\((First|Last) station\)", "", name, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", name).strip()

@st.cache_resource
def load_data():
    try:
        path = hf_hub_download(
            repo_id=REPO,
            filename="Delhi-Metro-Network.csv",
            repo_type="dataset"
        )
        df = pd.read_csv(path)
        df["Opening Date"] = pd.to_datetime(df["Opening Date"], errors="coerce")
        df["Opening Year"] = df["Opening Date"].dt.year

        def get_conn(stat_name):
            match = re.search(r"\[Conn:\s*(.*?)\]", stat_name)
            if match:
                return match.group(1).split(",")
            return []

        df["Connections"] = df["Station Name"].apply(get_conn)
        df["Is Interchange"] = df["Connections"].apply(lambda x: len(x) > 0)
        df["Node"] = df["Station Name"].apply(base_name)

        G = nx.Graph()
        for _, row in df.iterrows():
            G.add_node(row["Node"], line=row["Line"],
                       lat=row["Latitude"], lon=row["Longitude"])

        for line in df["Line"].unique():
            line_df = df[df["Line"] == line].sort_values("Distance from Start (km)")
            stations = line_df["Node"].tolist()
            for i in range(len(stations) - 1):
                G.add_edge(stations[i], stations[i+1], line=line)

        if "Noida Sector 51" in G and "Noida Sector 52" in G:
            G.add_edge("Noida Sector 51", "Noida Sector 52", line="Walkway")

        return df, G
    except Exception as e:
        st.error(f"Veri yuklenemedi: {e}")
        return None, None

with st.spinner("Loading metro network..."):
    df, G = load_data()

if df is not None and G is not None:
    all_stat = sorted(df["Station Name"].tolist())
    col1, col2 = st.columns(2)

    with col1:
        source = st.selectbox("From Station", all_stat, index=0)
    with col2:
        target = st.selectbox("To Station", all_stat, index=min(10, len(all_stat)-1))

    if st.button("Find Route"):
        source, target = base_name(source), base_name(target)
        if source == target:
            st.warning("Please select two different stations.")
        else:
            try:
                path = nx.shortest_path(G, source=source, target=target)

                st.success(f"Route found! **{len(path)-1} stops**")

                rows = []
                for i, station in enumerate(path):
                    j = min(i, len(path) - 2)
                    line = G.edges[path[j], path[j+1]].get("line", "")
                    rows.append({
                        "Stop": i + 1,
                        "Station": station,
                        "Line": line,
                        "Interchange": "Yes" if df[df["Node"] == station]["Is Interchange"].any() else ""
                    })

                route_df = pd.DataFrame(rows)
                st.dataframe(route_df, use_container_width=True)

                lines_used = route_df["Line"].unique().tolist()
                st.info(f"**Lines used:** {' → '.join(lines_used)}")

                interchanges = route_df[route_df["Interchange"] == "Yes"]["Station"].tolist()
                if interchanges:
                    st.info(f"**Interchange stations:** {', '.join(interchanges)}")

            except nx.NetworkXNoPath:
                st.error("No route found between these stations.")
            except nx.NodeNotFound as e:
                st.error(f"Station not found in network: {e}")
