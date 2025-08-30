
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy.optimize import curve_fit

st.set_page_config(layout="wide")
st.title("📉 Decline Curve Analysis TOOL")

# Arps Decline Functions
def arps_exponential(t, qi, di):
    return qi * np.exp(-di * t)

def arps_harmonic(t, qi, di):
    return qi / (1 + di * t)

def arps_hyperbolic(t, qi, di, b):
    return qi / (1 + b * di * t)**(1 / b)

uploaded_file = st.sidebar.file_uploader("📂 Upload Production File (.xlsx or .csv)", type=["xlsx", "csv"])

if uploaded_file:
    if uploaded_file.name.endswith('.csv'):
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_excel(uploaded_file)

    df['Date'] = pd.to_datetime(df['Date'])
    df['Time'] = (df['Date'] - df['Date'].min()).dt.days / 30

    st.success("✅ Data Loaded Successfully!")

    st.subheader("🧽 Edit or Delete Points (Double-click cells or delete rows)")
    df_editable = st.data_editor(df, num_rows="dynamic", use_container_width=True, key="editable_table")

    manual_toggle = st.sidebar.checkbox("✍️ Use Manual Qi, Di, b Values", value=False)

    # Inputs for manual values
    manual_qi = st.sidebar.number_input("Manual Qi", min_value=0.0, value=1000.0)
    manual_di = st.sidebar.number_input("Manual Di", min_value=0.0, value=0.1, format="%.5f")
    manual_b = st.sidebar.number_input("Manual b", min_value=0.0, value=0.5)

    if st.button("🔄 Update Graphs"):
        t = df_editable['Time'].values
        q = df_editable['Rate_bbl_per_day'].values
        t_forecast = np.linspace(0, max(t) + 24, 100)

        # Use either manual or fitted parameters
        if manual_toggle:
            qi, di, b = manual_qi, manual_di, manual_b
        else:
            try:
                popt, _ = curve_fit(arps_hyperbolic, t, q, bounds=(0, [1e5, 1, 1]))
                qi, di, b = popt
            except Exception as e:
                st.error(f"❌ Curve fitting failed: {e}")
                qi, di, b = 0, 0, 0

        if b == 0:
            decline_type = "Exponential"
            q_forecast = arps_exponential(t_forecast, qi, di)
        elif b == 1:
            decline_type = "Harmonic"
            q_forecast = arps_harmonic(t_forecast, qi, di)
        elif 0 < b < 1:
            decline_type = "Hyperbolic"
            q_forecast = arps_hyperbolic(t_forecast, qi, di, b)
        else:
            st.warning("⚠️ b should be between 0 and 1 for Hyperbolic. Defaulting to b=0.5")
            b = 0.5
            q_forecast = arps_hyperbolic(t_forecast, qi, di, b)
            decline_type = "Forced Hyperbolic"

        # Plot Rate vs Time
        st.subheader(f"📊 Rate vs Time - {decline_type}")
        fig1 = go.Figure()
        fig1.add_trace(go.Scatter(x=t, y=q, mode='markers', name='Actual'))
        fig1.add_trace(go.Scatter(x=t_forecast, y=q_forecast, mode='lines', name='Fitted Curve'))
        fig1.update_layout(xaxis_title="Time (months)", yaxis_title="Rate (bbl/day)", height=500)
        st.plotly_chart(fig1, use_container_width=True)

        # Plot Rate vs Cumulative
        st.subheader("📈 Rate vs Cumulative Production")
        q_full = df_editable['Rate_bbl_per_day'].values
        Np_full = df_editable['Cumulative_bbl'].values

        fig2 = px.scatter(
            x=Np_full,
            y=q_full,
            labels={"x": "Cumulative Production (Np)", "y": "Rate (bbl/day)"},
            title="Rate vs Cumulative Production",
        )
        fig2.update_traces(mode='lines+markers')
        st.plotly_chart(fig2, use_container_width=True)

        # Parameters display
        st.sidebar.subheader("📐 Parameters in Use")
        st.sidebar.write(f"**Qi**: {qi:.2f}")
        st.sidebar.write(f"**Di**: {di:.5f}")
        st.sidebar.write(f"**b**: {b:.3f}")
