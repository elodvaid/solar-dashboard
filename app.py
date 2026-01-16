import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import requests
import os
import numpy as np

# Safe Plotly import
try:
    import plotly.express as px
    PLOTLY_AVAILABLE = True
except ModuleNotFoundError:
    PLOTLY_AVAILABLE = False

# ---------------- CONFIG ----------------
API_KEY = "79fec4b075d1ff8ed45a5798e6fde4eb"
CITY = "Lagos"
COUNTRY = "NG"
PUSHOVER_APP_TOKEN = "a4zfyovpvufjp5xpxa4gy6u8apsak3"
DATA_FILE = "solar_data.csv"

# ---------------- PAGE ----------------
st.set_page_config(page_title="Solar Power Monitoring Dashboard", layout="wide")

# ---------------- CSS ----------------
st.markdown("""
<style>
.stApp {background: linear-gradient(135deg, #f0f7ff, #ffffff); font-family: 'Segoe UI', sans-serif;}
.card {background: white; border-radius: 14px; padding: 18px; box-shadow: 0 8px 25px rgba(0,0,0,0.08);}
.alert-high {background: linear-gradient(90deg, #ff4d4d, #ff9999); color: white; padding: 12px; border-radius: 10px; font-weight: bold;}
.alert-low {background: linear-gradient(90deg, #4da6ff, #99ccff); color: white; padding: 12px; border-radius: 10px; font-weight: bold;}
.charging {color: #16a34a; font-weight: bold;}
</style>
""", unsafe_allow_html=True)

# ---------------- HEADER ----------------
st.title("☀️ Solar Power Monitoring System")
st.caption("Live weather-based solar monitoring with real-time forecasting")

# ---------------- FETCH REAL FORECAST DATA ----------------
@st.cache_data(ttl=1800)
def fetch_real_solar_data():
    url = f"https://api.openweathermap.org/data/2.5/forecast?q={CITY},{COUNTRY}&appid={API_KEY}&units=metric"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        if response.status_code != 200 or "list" not in data:
            return pd.DataFrame()
    except:
        return pd.DataFrame()

    records = []
    battery_level = 40
    for item in data["list"]:
        date = datetime.fromtimestamp(item["dt"])
        temp = item["main"]["temp"]
        clouds = item["clouds"]["all"]
        sunlight_factor = max(0, (100 - clouds) / 100)
        panel_capacity_kw = 5
        power_output = panel_capacity_kw * sunlight_factor
        energy_generated = power_output * 3
        battery_level = min(100, battery_level + sunlight_factor * 5)
        efficiency = sunlight_factor * 90
        records.append({
            "DATE": date,
            "ENERGY_GENERATED_KWH": energy_generated,
            "POWER_OUTPUT_KW": power_output,
            "BATTERY_LEVEL_%": battery_level,
            "SYSTEM_EFFICIENCY_%": efficiency,
            "TEMPERATURE_C": temp
        })
    return pd.DataFrame(records)

# ---------------- LOAD OR GENERATE PAST DATA ----------------
def load_solar_data():
    today = datetime.now().replace(minute=0, second=0, microsecond=0)
    start_date = datetime(2025, 1, 1, 1)
    all_dates = pd.date_range(start=start_date, end=today, freq='3H')

    if os.path.exists(DATA_FILE):
        df = pd.read_csv(DATA_FILE)
        df["DATE"] = pd.to_datetime(df["DATE"], errors="coerce", infer_datetime_format=True)
        df = df.dropna(subset=["DATE"])
        df = df.set_index("DATE").reindex(all_dates).interpolate().reset_index()
        df.rename(columns={"index": "DATE"}, inplace=True)
    else:
        energy, power, battery, efficiency, temp = [], [], [], [], []
        battery_level = 40
        for dt in all_dates:
            hour = dt.hour
            sun_factor = max(0, np.sin((hour - 6) / 12 * np.pi))
            panel_capacity_kw = 5
            power_output = panel_capacity_kw * sun_factor
            energy_generated = power_output * 3
            battery_level = min(100, battery_level + sun_factor * 5)
            eff = sun_factor * 90
            t = np.random.uniform(24, 34) if sun_factor > 0 else np.random.uniform(20, 26)
            energy.append(energy_generated)
            power.append(power_output)
            battery.append(battery_level)
            efficiency.append(eff)
            temp.append(t)

        df = pd.DataFrame({
            "DATE": all_dates,
            "ENERGY_GENERATED_KWH": energy,
            "POWER_OUTPUT_KW": power,
            "BATTERY_LEVEL_%": battery,
            "SYSTEM_EFFICIENCY_%": efficiency,
            "TEMPERATURE_C": temp
        })
        df.to_csv(DATA_FILE, index=False)

    return df

# ---------------- SAVE DATA ----------------
def save_solar_data(df):
    df.to_csv(DATA_FILE, index=False)

# ---------------- FETCH AND MERGE DATA ----------------
df_new = fetch_real_solar_data()
df = load_solar_data()
if not df_new.empty:
    df = pd.concat([df, df_new], ignore_index=True).drop_duplicates(subset="DATE", keep="last")
    save_solar_data(df)

df["DATE"] = pd.to_datetime(df["DATE"])
df_display = df.set_index("DATE")

# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.title("⚙️ Settings")
    time_frame = st.selectbox("Time Frame", ["Hourly", "Daily"])
    st.markdown("---")
    st.subheader("📅 Select Date")
    selected_date = st.date_input("Choose a date", value=datetime.now().date())
    st.markdown("---")
    st.subheader("📲 Pushover Alerts")
    pushover_user_key = st.text_input("Enter Pushover User Key")

# ---------------- FILTER DATA BY DATE ----------------
df_filtered = df_display[df_display.index.date == selected_date]
if df_filtered.empty:
    st.warning(f"⚠️ No data available for {selected_date}")
    st.stop()

# ---------------- AGGREGATION ----------------
if time_frame == "Daily":
    df_filtered = df_filtered.resample("D").mean()

# ---------------- METRICS ----------------
st.subheader("🔋 System Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("☀️ Energy Generated (kWh)", f"{df_filtered['ENERGY_GENERATED_KWH'].sum():.2f}")
c2.metric("⚡ Avg Power Output (kW)", f"{df_filtered['POWER_OUTPUT_KW'].mean():.2f}")
c3.metric("🔋 Battery Level (%)", f"{df_filtered['BATTERY_LEVEL_%'].iloc[-1]:.1f}")
c4.metric("💹 Efficiency (%)", f"{df_filtered['SYSTEM_EFFICIENCY_%'].mean():.1f}")

# ---------------- BATTERY ----------------
st.subheader("🔌 Battery Charging Status")
battery_percent = int(df_filtered["BATTERY_LEVEL_%"].iloc[-1])
charging_power = df_filtered["POWER_OUTPUT_KW"].iloc[-1]
st.progress(battery_percent)
battery_capacity_kwh = 10
remaining_energy = battery_capacity_kwh * (1 - battery_percent / 100)
if charging_power > 0.3:
    hours_to_full = remaining_energy / charging_power
    st.markdown("⚡ <span class='charging'>Charging in progress</span>", unsafe_allow_html=True)
    st.info(f"⏳ Estimated time to full charge: **{hours_to_full:.1f} hours**")
else:
    st.warning("🌙 No solar input — charging paused")

# ---------------- TEMPERATURE ALERT ----------------
latest_temp = df_filtered["TEMPERATURE_C"].iloc[-1]
if "last_alert" not in st.session_state:
    st.session_state.last_alert = None
alert_type = None
if latest_temp > 26:
    alert_type = "HIGH"
    st.markdown(f"<div class='alert-high'>🔥 HIGH TEMPERATURE: {latest_temp:.1f}°C</div>", unsafe_allow_html=True)
elif latest_temp < 15:
    alert_type = "LOW"
    st.markdown(f"<div class='alert-low'>❄️ LOW TEMPERATURE: {latest_temp:.1f}°C</div>", unsafe_allow_html=True)
else:
    st.success(f"🌤️ Temperature Normal: {latest_temp:.1f}°C")
    st.session_state.last_alert = None

# ---------------- PUSHOVER ALERT ----------------
def send_pushover_alert(user_key, message):
    requests.post(
        "https://api.pushover.net/1/messages.json",
        data={
            "token": PUSHOVER_APP_TOKEN,
            "user": user_key,
            "message": message,
            "title": "Solar Dashboard Alert"
        },
        timeout=5
    )

if alert_type and pushover_user_key and st.session_state.last_alert != alert_type:
    send_pushover_alert(pushover_user_key, f"{alert_type} Temperature Alert\nCurrent temperature: {latest_temp:.1f}°C")
    st.session_state.last_alert = alert_type

# ---------------- ORIGINAL GRAPHS ----------------
st.subheader(f"📊 Performance Trends for {selected_date}")

if PLOTLY_AVAILABLE:
    st.plotly_chart(
        px.area(df_filtered, x=df_filtered.index, y="ENERGY_GENERATED_KWH", title="Energy Generated (kWh)"),
        use_container_width=True
    )
    st.plotly_chart(
        px.line(df_filtered, x=df_filtered.index, y="POWER_OUTPUT_KW", title="Power Output (kW)"),
        use_container_width=True
    )
    st.plotly_chart(
        px.line(df_filtered, x=df_filtered.index, y="TEMPERATURE_C", title="Temperature (°C)"),
        use_container_width=True
    )

# ---------------- PEAK TEMPERATURE GRAPH ----------------
st.subheader("🌡️ Peak Temperature Graph")
df_temp = df_filtered.copy().reset_index()
df_temp["PEAK_TEMP_LINE"] = 30  # Peak line

if PLOTLY_AVAILABLE:
    fig_peak = px.line(
        df_temp, 
        x="DATE", 
        y=["TEMPERATURE_C", "PEAK_TEMP_LINE"],
        labels={"value": "Temperature (°C)", "DATE": "Time", "variable": "Legend"},
        title="Temperature vs Peak (30°C)"
    )
    st.plotly_chart(fig_peak, use_container_width=True)
else:
    st.line_chart(df_temp.set_index("DATE")[["TEMPERATURE_C", "PEAK_TEMP_LINE"]])

# ---------------- OFF-PEAK TEMPERATURE GRAPH ----------------
st.subheader("🌡️ Off-Peak Temperature Graph")
df_temp["OFF_PEAK_TEMP_LINE"] = 22  # Off-Peak line

if PLOTLY_AVAILABLE:
    fig_offpeak = px.line(
        df_temp, 
        x="DATE", 
        y=["TEMPERATURE_C", "OFF_PEAK_TEMP_LINE"],
        labels={"value": "Temperature (°C)", "DATE": "Time", "variable": "Legend"},
        title="Temperature vs Off-Peak (22°C)"
    )
    st.plotly_chart(fig_offpeak, use_container_width=True)
else:
    st.line_chart(df_temp.set_index("DATE")[["TEMPERATURE_C", "OFF_PEAK_TEMP_LINE"]])

# ---------------- RAW DATA ----------------
with st.expander("📄 View Raw Data"):
    st.dataframe(df_filtered.reset_index())
