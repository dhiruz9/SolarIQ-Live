# SolarIQ Live

Streamlit dashboard reconstructed from the live notebook through Step 17.1. Uses Open-Meteo and WeatherAPI, browser geolocation or manual city search, and formula-based solar generation estimates. The historical ML models and database/API notebooks are not bundled or connected to this dashboard.

## Run locally
```sh
pip install -r requirements.txt
python -m streamlit run solariq_live.py --server.port 8503
```

## Deploy
Upload the four files in this archive to a GitHub repository. In Streamlit Community Cloud select the repository and branch, with `solariq_live.py` as the main file. In app Secrets enter:
```toml
WEATHERAPI_KEY = "YOUR_ACTUAL_API_KEY"
```
Never commit the actual key. Test manual city search, GPS permission, provider comparison and charts. Syntax checked; live API and cloud runtime not tested.
