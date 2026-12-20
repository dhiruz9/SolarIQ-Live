
import streamlit as st
import pandas as pd
import numpy as np
import requests
import plotly.express as px

st.set_page_config(
    page_title="SolarIQ Live",
    page_icon="☀️",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background: linear-gradient(145deg,#393b30,#151b20);
    color: white;
}
[data-testid="stMetric"] {
    background: rgba(255,255,255,0.09);
    padding: 20px;
    border-radius: 22px;
}
</style>
""", unsafe_allow_html=True)

st.title("☀️ SolarIQ Live")
st.caption("Global Solar Intelligence & Weather Forecast")

city = st.sidebar.text_input("Search City", "Dubai")

capacity = st.sidebar.number_input(
    "Solar Capacity (kW)",
    min_value=0.1,
    value=1.0
)

@st.cache_data(ttl=900)
def fetch(url, params):
    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    return response.json()

try:

    from streamlit_js_eval import get_geolocation

    mode = st.sidebar.radio(
        "Location Mode",
        ["Auto Location", "Manual Search"]
    )

    if mode == "Auto Location":
        location = get_geolocation()

        if not location or "coords" not in location:
            st.info("Allow browser location access or select Manual Search.")
            st.stop()

        gps = location["coords"]

        loc = {
            "name": "Current Location",
            "country": "",
            "latitude": gps["latitude"],
            "longitude": gps["longitude"]
        }


        try:
            address = fetch(
                "https://api.bigdatacloud.net/data/reverse-geocode-client",
                {
                    "latitude": loc["latitude"],
                    "longitude": loc["longitude"],
                    "localityLanguage": "en"
                }
            )

            area = address.get("locality", "")
            city_name = address.get("city", "")
            country = address.get("countryName", "")

            if area and city_name and area != city_name:
                loc["name"] = f"{area} ({city_name})"
            else:
                loc["name"] = area or city_name or "Current Location"

            loc["country"] = country

        except Exception:
            st.warning("Location name unavailable")

        st.sidebar.success("Location detected")


    else:
        locations = fetch(
            "https://geocoding-api.open-meteo.com/v1/search",
            {"name": city, "count": 10}
        ).get("results", [])

        if not locations:
            st.warning("City not found")
            st.stop()

        loc = st.sidebar.selectbox(
            "Select Location",
            locations,
            format_func=lambda x: (
                f"{x['name']}, {x.get('country', '')}"
            )
        )

    coords = {
        "latitude": loc["latitude"],
        "longitude": loc["longitude"],
        "timezone": "auto"
    }

    @st.fragment(run_every="15m")
    def dashboard():

        weather = fetch(
            "https://api.open-meteo.com/v1/forecast",
            {
                **coords,
                "current": (
                    "temperature_2m,relative_humidity_2m,"
                    "apparent_temperature,wind_speed_10m,"
                    "surface_pressure,shortwave_radiation"
                ),
                "hourly": (
                    "temperature_2m,shortwave_radiation,"
                    "uv_index,cloud_cover"
                ),
                "daily": (
                    "temperature_2m_max,temperature_2m_min,"
                    "sunrise,sunset"
                ),
                "forecast_days": 5
            }
        )

        air = fetch(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            {**coords, "current": "us_aqi"}
        )

        current = weather["current"]
        df = pd.DataFrame(weather["hourly"])
        df["time"] = pd.to_datetime(df["time"])

        radiation = df["shortwave_radiation"]
        temperature = df["temperature_2m"]

        cell_temp = temperature + (25 / 800) * radiation

        df["Power_kW"] = np.clip(
            capacity * (radiation / 1000)
            * (1 - 0.004 * (cell_temp - 25))
            * 0.86,
            0, capacity
        )

        df["Date"] = df["time"].dt.date

        daily = df.groupby("Date")["Power_kW"].sum()

        today = df[df["Date"] == df["Date"].iloc[0]]
        peak = today.loc[today["Power_kW"].idxmax()]

        st.header(f"📍 {loc['name']}, {loc.get('country','')}")
        st.caption(f"Local weather update: {current['time']}")

        st.metric(
            "Current Temperature",
            f"{current['temperature_2m']} °C"
        )

        # Five-day forecast

        st.subheader("5-Day Forecast")

        forecast = pd.DataFrame(weather["daily"])

        for i, row in forecast.iterrows():
            with st.expander(
                f"{row['time']} | "
                f"{row['temperature_2m_min']}° — "
                f"{row['temperature_2m_max']}°C"
            ):
                st.write("Sunrise:", row["sunrise"])
                st.write("Sunset:", row["sunset"])
                st.write(
                    "Estimated Energy:",
                    round(daily.iloc[i], 2), "kWh"
                )

        # Next 24-hour chart

        st.subheader("24-Hour Weather Forecast")

        now = pd.Timestamp(current["time"])

        next24 = df[
            df["time"] >= now.floor("h")
        ].head(24)

        fig = px.line(
            next24,
            x="time",
            y="temperature_2m",
            markers=True,
            template="plotly_dark"
        )

        fig.update_xaxes(rangeslider_visible=True)

        st.plotly_chart(fig, use_container_width=True)

        # Weather cards

        st.subheader("Weather Conditions")

        uv = next24["uv_index"].iloc[0]

        a, b, c = st.columns(3)

        a.metric("☀️ UV Index", uv)
        b.metric("💧 Humidity",
                 f"{current['relative_humidity_2m']}%")
        c.metric("🌡️ Real Feel",
                 f"{current['apparent_temperature']}°C")

        a, b, c = st.columns(3)

        a.metric("💨 Wind",
                 f"{current['wind_speed_10m']} km/h")
        b.metric("🧭 Pressure",
                 f"{current['surface_pressure']} hPa")
        c.metric("🌇 Sunset",
                 forecast["sunset"].iloc[0][-5:])

        st.metric("🌫️ US AQI", air["current"]["us_aqi"])



        with st.expander("Data Accuracy Check"):

            st.json({
                "GPS Latitude": loc["latitude"],
                "GPS Longitude": loc["longitude"],
                "API Latitude": weather.get("latitude"),
                "API Longitude": weather.get("longitude"),
                "Timezone": weather.get("timezone"),
                "Weather Update": current["time"],
                "Temperature (°C)": current["temperature_2m"],
                "Feels Like (°C)": current["apparent_temperature"],
                "UV Index": float(uv),
                "UV Forecast Time": str(next24["time"].iloc[0]),
                "US AQI": air["current"]["us_aqi"],
                "AQI Update": air["current"].get("time"),
                "Data Source": "Open-Meteo"
            })
            

        st.subheader("Weather Provider Comparison")

        try:
            api_key = st.secrets["WEATHERAPI_KEY"]
        except (KeyError, FileNotFoundError):
            api_key = st.sidebar.text_input(
                "WeatherAPI Key",
                type="password",
                key="weatherapi_key"
            )

        if api_key:
            try:
                secondary = fetch(
                    "https://api.weatherapi.com/v1/current.json",
                    {
                        "key": api_key,
                        "q": f"{loc['latitude']},{loc['longitude']}",
                        "aqi": "yes"
                    }
                )

                secondary_air = fetch(
                    "https://air-quality-api.open-meteo.com/v1/air-quality",
                    {
                        **coords,
                        "current": "pm2_5,pm10"
                    }
                )

                w = secondary["current"]
                aq = w.get("air_quality", {})
                om = secondary_air["current"]

                comparison = pd.DataFrame({
                    "Metric": [
                        "Temperature (°C)",
                        "UV Index",
                        "PM2.5 (µg/m³)",
                        "PM10 (µg/m³)",
                        "Last Updated"
                    ],
                    "Open-Meteo": [
                        current["temperature_2m"],
                        uv,
                        om.get("pm2_5"),
                        om.get("pm10"),
                        current["time"]
                    ],
                    "WeatherAPI": [
                        w["temp_c"],
                        w["uv"],
                        aq.get("pm2_5"),
                        aq.get("pm10"),
                        w["last_updated"]
                    ]
                })

                st.dataframe(
                    comparison.astype(str),
                    use_container_width=True,
                    hide_index=True
                )

                st.metric(
                    "Temperature Difference",
                    f"{abs(w['temp_c'] - current['temperature_2m']):.2f} °C"
                )

                st.success("Dual Weather API Connected")

            except Exception:
                st.warning("WeatherAPI unavailable. Check API key or plan.")
        else:
            st.info("Enter WeatherAPI key in sidebar.")

        # Circular Gauges
        import plotly.graph_objects as go

        st.subheader("Live Intelligence Gauges")

        def gauge(title, value, maximum, color, unit=""):
            fig = go.Figure(go.Indicator(
                mode="gauge+number",
                value=float(value),
                title={"text": title},
                number={"suffix": unit},
                gauge={
                    "axis": {"range": [0, maximum]},
                    "bar": {"color": color},
                    "bgcolor": "#252D35",
                    "borderwidth": 0
                }
            ))

            fig.update_layout(
                height=240,
                paper_bgcolor="rgba(0,0,0,0)",
                font={"color": "white"},
                margin=dict(l=25, r=25, t=50, b=10)
            )

            st.plotly_chart(
                fig, use_container_width=True
            )

        radiation_now = current["shortwave_radiation"]

        cell_now = (
            current["temperature_2m"]
            + (25 / 800) * radiation_now
        )

        power_now = np.clip(
            capacity * (radiation_now / 1000)
            * (1 - 0.004 * (cell_now - 25))
            * 0.86,
            0, capacity
        )

        a, b, c, d = st.columns(4)

        with a:
            gauge("UV Index", uv, max(12, uv), "#FFA500")

        with b:
            aqi = air["current"]["us_aqi"]
            gauge("Air Quality", aqi, max(500, aqi), "#FF5252")

        with c:
            gauge(
                "Solar Radiation", radiation_now,
                max(1200, radiation_now),
                "#FFD700", " W/m²"
            )

        with d:
            gauge(
                "Solar Power", round(power_now, 3),
                capacity, "#00C896", " kW"
            )

        # Solar intelligence

        st.subheader("⚡ Solar Power Intelligence")

        a, b, c = st.columns(3)

        a.metric("Peak Power", f"{peak['Power_kW']:.3f} kW")
        b.metric("Peak Time", peak["time"].strftime("%I:%M %p"))
        c.metric("Today's Energy", f"{daily.iloc[0]:.2f} kWh")

        st.metric(
            "Solar Radiation",
            f"{current['shortwave_radiation']} W/m²"
        )

        fig = px.area(
            df,
            x="time",
            y="Power_kW",
            title="5-Day Solar Power Forecast",
            template="plotly_dark",
            color_discrete_sequence=["#00C896"]
        )

        st.plotly_chart(fig, use_container_width=True)

        fig = px.bar(
            x=daily.index,
            y=daily.values,
            title="Daily Estimated Energy (kWh)",
            template="plotly_dark"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.caption(
            "Open-Meteo | Auto-refresh: 15 minutes | "
            "Virtual solar generation estimates"
        )

    dashboard()

except Exception as e:
    st.error(str(e))