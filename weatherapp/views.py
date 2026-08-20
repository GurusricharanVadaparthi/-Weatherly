from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import datetime
import json

from .models import SearchHistory, FavoriteCity
from .forms import RegisterForm

# ============================================================
# CONFIGURATION
# ============================================================

API_KEY = settings.OPENWEATHER_API_KEY
REQUEST_TIMEOUT = (10, 15)

# ============================================================
# INDIAN STATES
# ============================================================

INDIAN_STATES = {
    "andhra pradesh": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh",
    "assam": "Assam",
    "bihar": "Bihar",
    "chhattisgarh": "Chhattisgarh",
    "goa": "Goa",
    "gujarat": "Gujarat",
    "haryana": "Haryana",
    "himachal pradesh": "Himachal Pradesh",
    "jharkhand": "Jharkhand",
    "karnataka": "Karnataka",
    "kerala": "Kerala",
    "madhya pradesh": "Madhya Pradesh",
    "maharashtra": "Maharashtra",
    "manipur": "Manipur",
    "meghalaya": "Meghalaya",
    "mizoram": "Mizoram",
    "nagaland": "Nagaland",
    "odisha": "Odisha",
    "punjab": "Punjab",
    "rajasthan": "Rajasthan",
    "sikkim": "Sikkim",
    "tamil nadu": "Tamil Nadu",
    "telangana": "Telangana",
    "tripura": "Tripura",
    "uttar pradesh": "Uttar Pradesh",
    "uttarakhand": "Uttarakhand",
    "west bengal": "West Bengal",
}

INDIAN_STATE_LOCATIONS = {
    "andhra pradesh": "Amaravati",
    "arunachal pradesh": "Itanagar",
    "assam": "Dispur",
    "bihar": "Patna",
    "chhattisgarh": "Raipur",
    "goa": "Panaji",
    "gujarat": "Gandhinagar",
    "haryana": "Chandigarh",
    "himachal pradesh": "Shimla",
    "jharkhand": "Ranchi",
    "karnataka": "Bengaluru",
    "kerala": "Thiruvananthapuram",
    "madhya pradesh": "Bhopal",
    "maharashtra": "Mumbai",
    "manipur": "Imphal",
    "meghalaya": "Shillong",
    "mizoram": "Aizawl",
    "nagaland": "Kohima",
    "odisha": "Bhubaneswar",
    "punjab": "Chandigarh",
    "rajasthan": "Jaipur",
    "sikkim": "Gangtok",
    "tamil nadu": "Chennai",
    "telangana": "Hyderabad",
    "tripura": "Agartala",
    "uttar pradesh": "Lucknow",
    "uttarakhand": "Dehradun",
    "west bengal": "Kolkata",
}

INDIAN_UNION_TERRITORIES = {
    "andaman and nicobar islands": "Andaman and Nicobar Islands",
    "andaman and nicobar": "Andaman and Nicobar Islands",
    "chandigarh": "Chandigarh",
    "dadra and nagar haveli and daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra and nagar haveli and daman & diu": "Dadra and Nagar Haveli and Daman and Diu",
    "delhi": "Delhi",
    "delhi nct": "Delhi",
    "national capital territory of delhi": "Delhi",
    "jammu and kashmir": "Jammu and Kashmir",
    "jammu & kashmir": "Jammu and Kashmir",
    "ladakh": "Ladakh",
    "lakshadweep": "Lakshadweep",
    "puducherry": "Puducherry",
    "pondicherry": "Puducherry",
}

INDIAN_UT_LOCATIONS = {
    "andaman and nicobar islands": "Port Blair",
    "andaman and nicobar": "Port Blair",
    "chandigarh": "Chandigarh",
    "dadra and nagar haveli and daman and diu": "Daman",
    "dadra and nagar haveli and daman & diu": "Daman",
    "delhi": "New Delhi",
    "delhi nct": "New Delhi",
    "national capital territory of delhi": "New Delhi",
    "jammu and kashmir": "Srinagar",
    "jammu & kashmir": "Srinagar",
    "ladakh": "Leh",
    "lakshadweep": "Kavaratti",
    "puducherry": "Puducherry",
    "pondicherry": "Puducherry",
}

INDIAN_LOCATION_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mysore": "Mysuru",
    "mysuru": "Mysuru",
    "calcutta": "Kolkata",
    "bombay": "Mumbai",
    "madras": "Chennai",
    "pondicherry": "Puducherry",
    "trivandrum": "Thiruvananthapuram",
    "cochin": "Kochi",
    "coimbatore": "Coimbatore",
    "secunderabad": "Secunderabad",
    "jatani": "Jatani",
    "jatni": "Jatani",
}

# ============================================================
# ROBUST REQUEST SESSION
# ============================================================

def create_session():
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1,
        # Do not retry 429; retrying a rate-limit response can make it worse.
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


http_session = create_session()


def safe_get(url, timeout=REQUEST_TIMEOUT, headers=None):
    try:
        response = http_session.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectTimeout:
        print(f"Connection timeout: {url[:100]}...")
        return None
    except requests.exceptions.ReadTimeout:
        print(f"Read timeout: {url[:100]}...")
        return None
    except requests.exceptions.ConnectionError:
        print(f"Connection error: {url[:100]}...")
        return None
    except requests.exceptions.HTTPError as e:
        # Response objects for 4xx/5xx can evaluate to False, so check for None explicitly.
        status = e.response.status_code if e.response is not None else "unknown"
        print(f"HTTP error {status}: {url[:100]}...")
        return None
    except Exception as e:
        print(f"Unexpected request error: {e}")
        return None

# ============================================================
# HELPERS
# ============================================================

def get_wind_direction(degrees):
    directions = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    index = round(float(degrees or 0) / 22.5) % 16
    return directions[index]


def weather_code_to_owm(code, is_day=True):
    suffix = "d" if is_day else "n"
    mapping = {
        0: (f"01{suffix}", "Clear", "Clear sky"),
        1: (f"02{suffix}", "Clouds", "Mainly clear"),
        2: (f"03{suffix}", "Clouds", "Partly cloudy"),
        3: (f"04{suffix}", "Clouds", "Overcast"),
        45: (f"50{suffix}", "Mist", "Fog"),
        48: (f"50{suffix}", "Mist", "Depositing rime fog"),
        51: (f"09{suffix}", "Drizzle", "Light drizzle"),
        53: (f"09{suffix}", "Drizzle", "Moderate drizzle"),
        55: (f"09{suffix}", "Drizzle", "Dense drizzle"),
        56: (f"09{suffix}", "Drizzle", "Light freezing drizzle"),
        57: (f"09{suffix}", "Drizzle", "Dense freezing drizzle"),
        61: (f"10{suffix}", "Rain", "Slight rain"),
        63: (f"10{suffix}", "Rain", "Moderate rain"),
        65: (f"10{suffix}", "Rain", "Heavy rain"),
        66: (f"13{suffix}", "Rain", "Light freezing rain"),
        67: (f"13{suffix}", "Rain", "Heavy freezing rain"),
        71: (f"13{suffix}", "Snow", "Slight snow"),
        73: (f"13{suffix}", "Snow", "Moderate snow"),
        75: (f"13{suffix}", "Snow", "Heavy snow"),
        77: (f"13{suffix}", "Snow", "Snow grains"),
        80: (f"09{suffix}", "Rain", "Slight rain showers"),
        81: (f"09{suffix}", "Rain", "Moderate rain showers"),
        82: (f"09{suffix}", "Rain", "Violent rain showers"),
        85: (f"13{suffix}", "Snow", "Slight snow showers"),
        86: (f"13{suffix}", "Snow", "Heavy snow showers"),
        95: (f"11{suffix}", "Thunderstorm", "Thunderstorm"),
        96: (f"11{suffix}", "Thunderstorm", "Thunderstorm with slight hail"),
        99: (f"11{suffix}", "Thunderstorm", "Thunderstorm with heavy hail"),
    }
    return mapping.get(code, (f"01{suffix}", "Clear", "Unknown"))


def calculate_time_period(local_dt, sunrise, sunset):
    try:
        sunrise_hour, sunrise_minute = [int(x) for x in sunrise.split(":")]
        sunset_hour, sunset_minute = [int(x) for x in sunset.split(":")]

        current_minutes = local_dt.hour * 60 + local_dt.minute
        sunrise_minutes = sunrise_hour * 60 + sunrise_minute
        sunset_minutes = sunset_hour * 60 + sunset_minute

        dawn_start = sunrise_minutes - 30
        morning_end = sunrise_minutes + 240
        sunset_start = sunset_minutes - 60
        night_start = sunset_minutes + 30

        if current_minutes < dawn_start or current_minutes >= night_start:
            return "night"
        if dawn_start <= current_minutes < morning_end:
            return "morning"
        if morning_end <= current_minutes < sunset_start:
            return "afternoon"
        return "sunset"
    except Exception:
        if 5 <= local_dt.hour < 12:
            return "morning"
        if 12 <= local_dt.hour < 17:
            return "afternoon"
        if 17 <= local_dt.hour < 20:
            return "sunset"
        return "night"

# ============================================================
# GEOCODING SCORING
# ============================================================

def score_location_result(result, search_text, require_india=False, target_state=None):
    score = 0
    search_lower = search_text.strip().lower()
    name = str(result.get("name", "")).strip()
    name_lower = name.lower()
    country = str(result.get("country", "")).strip().upper()
    country_code = str(result.get("country_code", "")).strip().upper()
    state = str(result.get("state", "")).strip()
    state_lower = state.lower()
    admin1 = str(result.get("admin1", "")).strip()
    admin1_lower = admin1.lower()

    if require_india:
        if country == "IN" or country_code == "IN":
            score += 1000
        else:
            score -= 1000

    if name_lower == search_lower:
        score += 500

    if target_state:
        target_lower = target_state.lower()
        if state_lower == target_lower:
            score += 700
        if admin1_lower == target_lower:
            score += 700
        if name_lower == target_lower:
            score += 800

    if search_lower in name_lower:
        score += 100

    if require_india and country == "IN":
        score += 200

    population = result.get("population", 0) or 0
    if population > 1000000:
        score += 50
    elif population > 100000:
        score += 25

    return score


def find_best_owm_location(city, require_india=False):
    search_text = city.strip()
    if not search_text:
        return None

    search_lower = search_text.lower()
    is_indian_state = search_lower in INDIAN_STATES
    target_state = INDIAN_STATES.get(search_lower)

    if is_indian_state:
        query = f"{target_state},IN"
    elif require_india:
        query = f"{search_text},IN"
    else:
        query = search_text

    url = (
        "https://api.openweathermap.org/geo/1.0/direct"
        f"?q={requests.utils.quote(query)}"
        "&limit=10"
        f"&appid={API_KEY}"
    )

    results = safe_get(url)
    if not results or not isinstance(results, list):
        return None

    candidates = []
    for result in results:
        candidate = {
            "name": result.get("name", ""),
            "lat": result.get("lat"),
            "lon": result.get("lon"),
            "country": result.get("country", ""),
            "state": result.get("state", ""),
            "country_code": result.get("country", ""),
            "admin1": result.get("state", ""),
        }

        if candidate["lat"] is None or candidate["lon"] is None:
            continue

        score = score_location_result(
            candidate,
            search_text,
            require_india=(is_indian_state or require_india),
            target_state=target_state,
        )
        candidate["_score"] = score
        candidates.append(candidate)

    if not candidates:
        return None

    candidates.sort(key=lambda item: item["_score"], reverse=True)
    best = candidates[0]

    if is_indian_state or require_india:
        if best.get("country", "").upper() != "IN":
            print(f"Rejected wrong-country result for {search_text}")
            return None

    print(
        f"OWM selected: {best.get('name')}, {best.get('country')} "
        f"({best.get('lat')}, {best.get('lon')})"
    )
    return best


def find_best_open_meteo_location(city, require_india=False):
    search_text = city.strip()
    if not search_text:
        return None

    search_lower = search_text.lower()
    is_indian_state = search_lower in INDIAN_STATES
    target_state = INDIAN_STATES.get(search_lower)

    url = (
        "https://geocoding-api.open-meteo.com/v1/search"
        f"?name={requests.utils.quote(search_text)}"
        "&count=10"
        "&language=en"
        "&format=json"
    )

    if is_indian_state or require_india:
        url += "&countryCode=IN"

    data = safe_get(url)
    if not data:
        return None

    results = data.get("results", [])
    if not results:
        return None

    candidates = []
    for result in results:
        candidate = {
            "name": result.get("name", ""),
            "lat": result.get("latitude"),
            "lon": result.get("longitude"),
            "country": result.get("country_code", ""),
            "country_code": result.get("country_code", ""),
            "state": result.get("admin1", ""),
            "admin1": result.get("admin1", ""),
            "population": result.get("population", 0),
        }

        if candidate["lat"] is None or candidate["lon"] is None:
            continue

        score = score_location_result(
            candidate,
            search_text,
            require_india=(is_indian_state or require_india),
            target_state=target_state,
        )
        candidate["_score"] = score
        candidates.append(candidate)

    if not candidates:
        return None

    candidates.sort(key=lambda item: item["_score"], reverse=True)
    best = candidates[0]

    if is_indian_state or require_india:
        if best.get("country", "").upper() != "IN":
            print(f"Rejected wrong Open-Meteo result for {search_text}")
            return None

    print(
        f"Open-Meteo selected: {best.get('name')}, {best.get('country')} "
        f"({best.get('lat')}, {best.get('lon')})"
    )
    return best

# ============================================================
# OPENWEATHERMAP FALLBACK
# ============================================================

def get_openweather_fallback(city_name, country, lat, lon, units="metric"):
    """
    Used only when Open-Meteo is unavailable/rate-limited.
    Keeps the same response keys expected by the existing Weatherly frontend.
    """
    print(f"Using OpenWeatherMap fallback for {city_name}")

    if not API_KEY:
        return {"error": "Weather services are temporarily unavailable."}

    current_url = (
        "https://api.openweathermap.org/data/2.5/weather"
        f"?lat={lat}&lon={lon}&appid={API_KEY}&units={units}"
    )
    forecast_url = (
        "https://api.openweathermap.org/data/2.5/forecast"
        f"?lat={lat}&lon={lon}&appid={API_KEY}&units={units}"
    )
    aqi_url = (
        "https://api.openweathermap.org/data/2.5/air_pollution"
        f"?lat={lat}&lon={lon}&appid={API_KEY}"
    )

    current_data = safe_get(current_url)
    if not current_data or "main" not in current_data:
        return {"error": "Weather services are temporarily unavailable."}

    forecast_data = safe_get(forecast_url) or {}
    aqi_data = safe_get(aqi_url) or {}

    main_data = current_data.get("main", {})
    wind = current_data.get("wind", {})
    clouds = current_data.get("clouds", {})
    sys_data = current_data.get("sys", {})
    weather_list = current_data.get("weather", [])
    weather = weather_list[0] if weather_list else {}

    timezone_offset = int(current_data.get("timezone", 0) or 0)
    utc_now = datetime.datetime.utcnow()
    city_local_time = utc_now + datetime.timedelta(seconds=timezone_offset)

    sunrise = "06:00"
    sunset = "18:00"

    if sys_data.get("sunrise"):
        sunrise_dt = (
            datetime.datetime.utcfromtimestamp(sys_data["sunrise"])
            + datetime.timedelta(seconds=timezone_offset)
        )
        sunrise = sunrise_dt.strftime("%H:%M")

    if sys_data.get("sunset"):
        sunset_dt = (
            datetime.datetime.utcfromtimestamp(sys_data["sunset"])
            + datetime.timedelta(seconds=timezone_offset)
        )
        sunset = sunset_dt.strftime("%H:%M")

    rain_data = current_data.get("rain", {})
    snow_data = current_data.get("snow", {})
    rain_amount = float(rain_data.get("1h", rain_data.get("3h", 0)) or 0)
    snow_amount = float(snow_data.get("1h", snow_data.get("3h", 0)) or 0)
    precipitation = rain_amount + snow_amount

    # OpenWeather AQI (1 to 5)
    aqi_value = None
    aqi_label = "N/A"
    aqi_color = "#888"

    try:
        pollution_list = aqi_data.get("list", [])
        if pollution_list:
            raw_aqi = pollution_list[0].get("main", {}).get("aqi")
            aqi_map = {
                1: ("Good", "#51cf66"),
                2: ("Fair", "#94d82d"),
                3: ("Moderate", "#ffd43b"),
                4: ("Poor", "#ff922b"),
                5: ("Very Poor", "#ff6b6b"),
            }
            if raw_aqi in aqi_map:
                aqi_value = raw_aqi
                aqi_label, aqi_color = aqi_map[raw_aqi]
    except Exception as e:
        print(f"OpenWeather AQI error: {e}")

    forecast_items = forecast_data.get("list", [])

    # OpenWeather free forecast is in 3-hour intervals.
    hourly = []
    for item in forecast_items[:8]:
        try:
            item_time = (
                datetime.datetime.utcfromtimestamp(item["dt"])
                + datetime.timedelta(seconds=timezone_offset)
            )
            item_weather_list = item.get("weather", [])
            item_weather = item_weather_list[0] if item_weather_list else {}
            item_main = item.get("main", {})
            item_wind = item.get("wind", {})

            hourly.append({
                "time": item_time.strftime("%H:%M"),
                "temp": round(item_main.get("temp", 0)),
                "feels_like": round(item_main.get("feels_like", 0)),
                "icon": item_weather.get("icon", "01d"),
                "humidity": item_main.get("humidity", 0),
                "wind": round(item_wind.get("speed", 0) or 0, 1),
                "pop": round((item.get("pop", 0) or 0) * 100),
            })
        except Exception as e:
            print(f"OpenWeather hourly processing error: {e}")

    # Group 3-hour forecast entries by date.
    grouped_days = {}
    for item in forecast_items:
        try:
            item_time = (
                datetime.datetime.utcfromtimestamp(item["dt"])
                + datetime.timedelta(seconds=timezone_offset)
            )
            date_key = item_time.strftime("%Y-%m-%d")
            grouped_days.setdefault(date_key, []).append(item)
        except Exception:
            continue

    daily_list = []

    for date_key, entries in list(grouped_days.items())[:6]:
        if not entries:
            continue

        try:
            date_obj = datetime.datetime.strptime(date_key, "%Y-%m-%d")
            temps_min = []
            temps_max = []
            feels = []
            precipitation_values = []
            pops = []
            winds = []

            representative = entries[0]
            closest_to_noon = 100

            for item in entries:
                item_main = item.get("main", {})
                temps_min.append(item_main.get("temp_min", item_main.get("temp", 0)))
                temps_max.append(item_main.get("temp_max", item_main.get("temp", 0)))
                feels.append(item_main.get("feels_like", item_main.get("temp", 0)))

                item_rain = item.get("rain", {}).get("3h", 0) or 0
                item_snow = item.get("snow", {}).get("3h", 0) or 0
                precipitation_values.append(item_rain + item_snow)
                pops.append((item.get("pop", 0) or 0) * 100)
                winds.append(item.get("wind", {}).get("speed", 0) or 0)

                item_local_time = (
                    datetime.datetime.utcfromtimestamp(item["dt"])
                    + datetime.timedelta(seconds=timezone_offset)
                )
                noon_distance = abs(item_local_time.hour - 12)

                if noon_distance < closest_to_noon:
                    closest_to_noon = noon_distance
                    representative = item

            rep_weather_list = representative.get("weather", [])
            rep_weather = rep_weather_list[0] if rep_weather_list else {}

            day_temp_min = round(min(temps_min or [0]))
            day_temp_max = round(max(temps_max or [0]))

            daily_list.append({
                "date": date_key,
                "day": date_obj.strftime("%a"),
                "day_full": date_obj.strftime("%A"),
                "day_short": date_obj.strftime("%b %d"),
                "temp_min": day_temp_min,
                "temp_max": day_temp_max,
                "temp_avg": round((day_temp_min + day_temp_max) / 2),
                "feels_max": round(max(feels or [0])),
                "feels_min": round(min(feels or [0])),
                "icon": rep_weather.get("icon", "01d"),
                "main": rep_weather.get("main", "Clear"),
                "description": rep_weather.get("description", "Weather").capitalize(),
                "precipitation": round(sum(precipitation_values), 1),
                "pop": round(max(pops or [0])),
                "wind": round(max(winds or [0]), 1),
                "uv": 0,
                "is_today": date_key == city_local_time.strftime("%Y-%m-%d"),
                "is_forecast": len(daily_list) >= 5,
            })

        except Exception as e:
            print(f"OpenWeather daily processing error: {e}")

    icon = weather.get("icon", "01d")
    main = weather.get("main", "Clear")
    description = weather.get("description", "Weather information available").capitalize()
    is_daytime = icon.endswith("d")

    if daily_list:
        today_forecast = next(
            (day for day in daily_list if day.get("is_today")),
            daily_list[0],
        )
        real_temp_min = today_forecast["temp_min"]
        real_temp_max = today_forecast["temp_max"]
        today_pop = today_forecast["pop"]
        today_precip = today_forecast["precipitation"]
    else:
        real_temp_min = round(main_data.get("temp_min", main_data.get("temp", 0)))
        real_temp_max = round(main_data.get("temp_max", main_data.get("temp", 0)))
        today_pop = 0
        today_precip = precipitation

    visibility = round(
        (current_data.get("visibility", 10000) or 10000) / 1000,
        1,
    )

    return {
        "city": current_data.get("name", city_name) or city_name,
        "country": sys_data.get("country", country) or country,
        "lat": lat,
        "lon": lon,
        "temp": round(main_data.get("temp", 0)),
        "feels_like": round(main_data.get("feels_like", 0)),
        "temp_min": real_temp_min,
        "temp_max": real_temp_max,
        "humidity": main_data.get("humidity", 0),
        "pressure": main_data.get("pressure", 1013),
        "visibility": visibility,
        "wind_speed": round(wind.get("speed", 0) or 0, 1),
        "wind_deg": wind.get("deg", 0),
        "wind_direction": get_wind_direction(wind.get("deg", 0)),
        "wind_gusts": round(wind.get("gust", 0) or 0, 1),
        "cloudiness": clouds.get("all", 0),
        "precipitation": round(precipitation, 1),
        "description": description,
        "icon": icon,
        "main": main,
        "sunrise": sunrise,
        "sunset": sunset,
        "aqi": aqi_value,
        "aqi_label": aqi_label,
        "aqi_color": aqi_color,
        "daily": daily_list,
        "hourly": hourly,
        "day": city_local_time.strftime("%A, %B %d — %H:%M"),
        "local_hour": city_local_time.hour,
        "is_daytime": is_daytime,
        "time_period": calculate_time_period(city_local_time, sunrise, sunset),
        "units": units,
        "data_source": "OpenWeatherMap (Fallback)",
        "timezone": "",
        "timezone_offset_seconds": timezone_offset,
        "server_utc_timestamp": int(utc_now.timestamp() * 1000),
        "current_time_iso": city_local_time.strftime("%Y-%m-%dT%H:%M"),
        "rain_amount": round(rain_amount, 2),
        "snow_amount": round(snow_amount, 2),
        "is_raining": rain_amount > 0,
        "is_snowing": snow_amount > 0,
        "humidity_val": main_data.get("humidity", 0),
        "cloud_cover": clouds.get("all", 0),
        "pop_max_3h": hourly[0]["pop"] if hourly else 0,
        "today_pop": today_pop,
        "today_precip": round(today_precip, 1),
    }

# ============================================================
# MAIN WEATHER FUNCTION
# ============================================================

def get_weather_data(city=None, lat=None, lon=None, units="metric"):
    try:
        # ==========================================
        # STEP 1: GET COORDINATES
        # ==========================================
        if city:
            city_name = None
            country = ""
            lat = None
            lon = None

            original_search = city.strip()
            search_key = " ".join(original_search.lower().split())

            state_display_name = INDIAN_STATES.get(search_key)
            ut_display_name = INDIAN_UNION_TERRITORIES.get(search_key)

            if state_display_name:
                lookup_city = INDIAN_STATE_LOCATIONS[search_key]
                display_location_name = state_display_name
            elif ut_display_name:
                lookup_city = INDIAN_UT_LOCATIONS[search_key]
                display_location_name = ut_display_name
            else:
                lookup_city = INDIAN_LOCATION_ALIASES.get(
                    search_key, original_search
                )
                display_location_name = None

            require_india = bool(state_display_name or ut_display_name)

            # ATTEMPT 1: OpenWeatherMap
            if API_KEY:
                try:
                    location = find_best_owm_location(
                        lookup_city, require_india=require_india
                    )
                    if location:
                        lat = location["lat"]
                        lon = location["lon"]
                        city_name = location.get("name", city)
                        country = location.get("country", "")
                except Exception as e:
                    print(f"OpenWeatherMap geocoding failed: {e}")

            # ATTEMPT 2: Open-Meteo
            if not city_name:
                try:
                    location = find_best_open_meteo_location(
                        lookup_city, require_india=require_india
                    )
                    if location:
                        lat = location["lat"]
                        lon = location["lon"]
                        city_name = location.get("name", city)
                        country = location.get("country", "")
                except Exception as e:
                    print(f"Open-Meteo geocoding failed: {e}")

            if display_location_name and lat is not None and lon is not None:
                city_name = display_location_name
                country = "IN"

            if not city_name or lat is None or lon is None:
                return {
                    "error": f'City "{city}" not found. Please check the spelling.'
                }

        else:
            # REVERSE GEOCODING
            city_name = None
            country = ""

            try:
                bdc_url = (
                    "https://api.bigdatacloud.net/data/reverse-geocode-client"
                    f"?latitude={lat}&longitude={lon}&localityLanguage=en"
                )
                bdc_res = safe_get(bdc_url)
                if bdc_res:
                    city_name = (
                        bdc_res.get("city")
                        or bdc_res.get("locality")
                        or bdc_res.get("principalSubdivision")
                        or bdc_res.get("countryName")
                    )
                    country = bdc_res.get("countryCode", "")
            except Exception as e:
                print(f"BigDataCloud reverse geocoding failed: {e}")

            if not city_name and API_KEY:
                try:
                    owm_url = (
                        "https://api.openweathermap.org/geo/1.0/reverse"
                        f"?lat={lat}&lon={lon}&limit=1&appid={API_KEY}"
                    )
                    owm_res = safe_get(owm_url)
                    if owm_res and isinstance(owm_res, list) and len(owm_res) > 0:
                        city_name = owm_res[0].get("name")
                        country = owm_res[0].get("country", country)
                except Exception as e:
                    print(f"OWM reverse geocoding failed: {e}")

            if not city_name:
                try:
                    nom_url = (
                        "https://nominatim.openstreetmap.org/reverse"
                        f"?lat={lat}&lon={lon}&format=json"
                    )
                    headers = {"User-Agent": "Weatherly/1.0"}
                    nom_response = http_session.get(
                        nom_url, timeout=REQUEST_TIMEOUT, headers=headers
                    )
                    if nom_response.status_code == 200:
                        nom_data = nom_response.json()
                        addr = nom_data.get("address", {})
                        city_name = (
                            addr.get("city")
                            or addr.get("town")
                            or addr.get("village")
                            or addr.get("suburb")
                            or addr.get("county")
                            or addr.get("state")
                        )
                        country = addr.get("country_code", country).upper()
                except Exception as e:
                    print(f"Nominatim reverse geocoding failed: {e}")

            if not city_name:
                city_name = (
                    f"Location ({round(float(lat), 2)}, {round(float(lon), 2)})"
                )

        # ==========================================
        # STEP 2: WEATHER FROM OPEN-METEO
        # ==========================================
        temp_unit = "celsius" if units == "metric" else "fahrenheit"
        wind_unit = "ms" if units == "metric" else "mph"

        om_url = (
            "https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}"
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,"
            "is_day,precipitation,rain,showers,snowfall,weather_code,"
            "cloud_cover,pressure_msl,surface_pressure,wind_speed_10m,"
            "wind_direction_10m,wind_gusts_10m"
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,"
            "apparent_temperature_max,apparent_temperature_min,"
            "precipitation_sum,precipitation_probability_max,"
            "wind_speed_10m_max,sunrise,sunset,uv_index_max"
            "&hourly=temperature_2m,apparent_temperature,weather_code,"
            "precipitation_probability,precipitation,wind_speed_10m,"
            "relative_humidity_2m,visibility"
            f"&temperature_unit={temp_unit}&wind_speed_unit={wind_unit}"
            "&timezone=auto&forecast_days=10&models=best_match"
        )

        om_data = safe_get(om_url)

        # IMPORTANT CHANGE:
        # If Render is rate-limited by Open-Meteo, use OpenWeatherMap
        # instead of returning an error to the frontend.
        if not om_data or "current" not in om_data:
            print(
                "Open-Meteo unavailable. "
                "Switching to OpenWeatherMap fallback."
            )
            return get_openweather_fallback(
                city_name=city_name,
                country=country,
                lat=lat,
                lon=lon,
                units=units,
            )

        current = om_data["current"]

        # STEP 3: AIR QUALITY
        aqi_url = (
            "https://air-quality-api.open-meteo.com/v1/air-quality"
            f"?latitude={lat}&longitude={lon}"
            "&current=european_aqi,us_aqi,pm10,pm2_5"
        )
        aqi_data = safe_get(aqi_url) or {}

        # CURRENT WEATHER
        weather_code = current.get("weather_code", 0)
        is_day = bool(current.get("is_day", 1))
        icon, main, description = weather_code_to_owm(weather_code, is_day=is_day)

        # PRECIPITATION
        precipitation = float(current.get("precipitation", 0) or 0)
        rain_amount = float(current.get("rain", 0) or 0)
        showers_amount = float(current.get("showers", 0) or 0)
        snowfall_amount = float(current.get("snowfall", 0) or 0)
        cloud_cover = float(current.get("cloud_cover", 0) or 0)
        humidity = float(current.get("relative_humidity_2m", 0) or 0)
        total_rain = max(precipitation, rain_amount, showers_amount)

        # HOURLY INDEX
        current_hour_index = 0
        current_api_time = current.get("time", "")
        hourly_data = om_data.get("hourly", {})
        hourly_times = hourly_data.get("time", []) if isinstance(hourly_data, dict) else []

        if current_api_time and hourly_times:
            if current_api_time in hourly_times:
                current_hour_index = hourly_times.index(current_api_time)
            else:
                try:
                    current_dt = datetime.datetime.fromisoformat(current_api_time)
                    current_hour_index = min(
                        range(len(hourly_times)),
                        key=lambda i: abs(
                            datetime.datetime.fromisoformat(hourly_times[i]) - current_dt
                        ),
                    )
                except Exception:
                    current_hour_index = 0

        # NEXT 3 HOURS
        next_hours_pop_max = 0
        next_hours_precip_total = 0

        try:
            h = om_data.get("hourly", {})
            pops = h.get("precipitation_probability", [])
            precips = h.get("precipitation", [])

            for i in range(current_hour_index, min(current_hour_index + 3, len(pops))):
                if i < len(pops) and pops[i] is not None:
                    next_hours_pop_max = max(next_hours_pop_max, pops[i] or 0)
                if i < len(precips) and precips[i] is not None:
                    next_hours_precip_total += precips[i] or 0
        except Exception as e:
            print(f"Hourly rain analysis error: {e}")

        # TODAY'S PRECIPITATION
        today_pop = 0
        today_precip = 0

        try:
            daily = om_data.get("daily", {})
            today_pop = daily.get("precipitation_probability_max", [0])[0] or 0
            today_precip = daily.get("precipitation_sum", [0])[0] or 0
        except Exception:
            pass

        # RAIN / SNOW DETECTION
        is_raining = False
        is_snowing = False

        if snowfall_amount > 0:
            main = "Snow"
            description = "Heavy snow" if snowfall_amount > 2 else "Light snow"
            is_snowing = True
        else:
            rain_codes = [51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82]

            if total_rain >= 0.1:
                is_raining = True
                if total_rain > 4:
                    main = "Rain"
                    description = "Heavy rain"
                    icon = "10d" if is_day else "10n"
                elif total_rain > 1:
                    main = "Rain"
                    description = "Moderate rain"
                    icon = "10d" if is_day else "10n"
                else:
                    main = "Drizzle"
                    description = "Light rain"
                    icon = "09d" if is_day else "09n"
            elif weather_code in rain_codes:
                if cloud_cover >= 85:
                    main = "Clouds"
                    description = "Mostly Cloudy"
                    icon = "04d" if is_day else "04n"
                elif cloud_cover >= 60:
                    main = "Clouds"
                    description = "Partly Cloudy"
                    icon = "03d" if is_day else "03n"
                else:
                    main = "Clouds"
                    description = "Cloudy"
                    icon = "02d" if is_day else "02n"
            elif next_hours_precip_total > 0.5 and next_hours_pop_max >= 50:
                description = "Rain expected soon"

        # VISIBILITY
        visibility = 10

        try:
            if "hourly" in om_data and "visibility" in om_data["hourly"]:
                vis = om_data["hourly"]["visibility"][current_hour_index]
                if vis:
                    visibility = round(vis / 1000, 1)
        except Exception:
            visibility = 10

        # 10-DAY FORECAST
        daily_list = []
        real_temp_min = round(current["temperature_2m"])
        real_temp_max = round(current["temperature_2m"])
        sunrise = "06:00"
        sunset = "18:00"

        if "daily" in om_data:
            daily = om_data["daily"]

            for i in range(min(10, len(daily.get("time", [])))):
                try:
                    date_obj = datetime.datetime.strptime(daily["time"][i], "%Y-%m-%d")
                    day_weather_code = daily["weather_code"][i]
                    d_icon, d_main, d_desc = weather_code_to_owm(
                        day_weather_code, is_day=True
                    )

                    daily_list.append({
                        "date": daily["time"][i],
                        "day": date_obj.strftime("%a"),
                        "day_full": date_obj.strftime("%A"),
                        "day_short": date_obj.strftime("%b %d"),
                        "temp_min": round(daily["temperature_2m_min"][i]),
                        "temp_max": round(daily["temperature_2m_max"][i]),
                        "temp_avg": round(
                            (
                                daily["temperature_2m_min"][i]
                                + daily["temperature_2m_max"][i]
                            ) / 2
                        ),
                        "feels_max": round(daily["apparent_temperature_max"][i]),
                        "feels_min": round(daily["apparent_temperature_min"][i]),
                        "icon": d_icon,
                        "main": d_main,
                        "description": d_desc,
                        "precipitation": round(daily["precipitation_sum"][i] or 0, 1),
                        "pop": daily["precipitation_probability_max"][i] or 0,
                        "wind": round(daily["wind_speed_10m_max"][i] or 0, 1),
                        "uv": daily["uv_index_max"][i] or 0,
                        "is_today": i == 0,
                        "is_forecast": i >= 5,
                    })
                except (KeyError, TypeError, IndexError) as e:
                    print(f"Error processing day {i}: {e}")
                    continue

            if daily_list:
                real_temp_min = daily_list[0]["temp_min"]
                real_temp_max = daily_list[0]["temp_max"]

            try:
                sunrise_dt = datetime.datetime.fromisoformat(daily["sunrise"][0])
                sunset_dt = datetime.datetime.fromisoformat(daily["sunset"][0])
                sunrise = sunrise_dt.strftime("%H:%M")
                sunset = sunset_dt.strftime("%H:%M")
            except Exception:
                pass

        # HOURLY FORECAST
        hourly = []

        if "hourly" in om_data:
            h = om_data["hourly"]

            try:
                for i in range(
                    current_hour_index,
                    min(current_hour_index + 24, len(h["time"])),
                ):
                    time_obj = datetime.datetime.fromisoformat(h["time"][i])
                    h_code = h["weather_code"][i]
                    h_is_day = 6 <= time_obj.hour <= 18
                    h_icon, _, _ = weather_code_to_owm(h_code, is_day=h_is_day)

                    hourly.append({
                        "time": time_obj.strftime("%H:%M"),
                        "temp": round(h["temperature_2m"][i]),
                        "feels_like": round(h["apparent_temperature"][i]),
                        "icon": h_icon,
                        "humidity": h["relative_humidity_2m"][i],
                        "wind": round(h["wind_speed_10m"][i] or 0, 1),
                        "pop": h["precipitation_probability"][i] or 0,
                    })

                hourly = hourly[:8]

            except Exception as e:
                print(f"Hourly forecast error: {e}")

        # AIR QUALITY
        aqi_value = None
        aqi_label = "N/A"
        aqi_color = "#888"

        if aqi_data.get("current"):
            eu_aqi = aqi_data["current"].get("european_aqi")

            if eu_aqi is not None:
                if eu_aqi <= 20:
                    aqi_value, aqi_label, aqi_color = 1, "Good", "#51cf66"
                elif eu_aqi <= 40:
                    aqi_value, aqi_label, aqi_color = 2, "Fair", "#94d82d"
                elif eu_aqi <= 60:
                    aqi_value, aqi_label, aqi_color = 3, "Moderate", "#ffd43b"
                elif eu_aqi <= 80:
                    aqi_value, aqi_label, aqi_color = 4, "Poor", "#ff922b"
                else:
                    aqi_value, aqi_label, aqi_color = 5, "Very Poor", "#ff6b6b"

        # LOCAL TIME
        utc_offset_seconds = om_data.get("utc_offset_seconds", 0)
        timezone_name = om_data.get("timezone", "UTC")
        utc_now = datetime.datetime.utcnow()
        city_local_time = utc_now + datetime.timedelta(seconds=utc_offset_seconds)
        local_time = city_local_time.strftime("%A, %B %d — %H:%M")
        local_hour = city_local_time.hour

        time_period = calculate_time_period(city_local_time, sunrise, sunset)

        return {
            "city": city_name,
            "country": country,
            "lat": lat,
            "lon": lon,
            "temp": round(current["temperature_2m"]),
            "feels_like": round(current["apparent_temperature"]),
            "temp_min": real_temp_min,
            "temp_max": real_temp_max,
            "humidity": current["relative_humidity_2m"],
            "pressure": round(current.get("pressure_msl", 1013)),
            "visibility": visibility,
            "wind_speed": round(current["wind_speed_10m"], 1),
            "wind_deg": current.get("wind_direction_10m", 0),
            "wind_direction": get_wind_direction(current.get("wind_direction_10m", 0)),
            "wind_gusts": round(current.get("wind_gusts_10m", 0), 1),
            "cloudiness": current.get("cloud_cover", 0),
            "precipitation": round(current.get("precipitation", 0), 1),
            "description": description,
            "icon": icon,
            "main": main,
            "sunrise": sunrise,
            "sunset": sunset,
            "aqi": aqi_value,
            "aqi_label": aqi_label,
            "aqi_color": aqi_color,
            "daily": daily_list,
            "hourly": hourly,
            "day": local_time,
            "local_hour": local_hour,
            "is_daytime": is_day,
            "time_period": time_period,
            "units": units,
            "data_source": "Open-Meteo",
            "timezone": timezone_name,
            "timezone_offset_seconds": utc_offset_seconds,
            "server_utc_timestamp": int(utc_now.timestamp() * 1000),
            "current_time_iso": current.get("time", ""),
            "rain_amount": round(total_rain, 2),
            "snow_amount": round(snowfall_amount, 2),
            "is_raining": is_raining,
            "is_snowing": is_snowing,
            "humidity_val": humidity,
            "cloud_cover": cloud_cover,
            "pop_max_3h": next_hours_pop_max,
            "today_pop": today_pop,
            "today_precip": round(today_precip, 1),
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": f"Something went wrong: {str(e)}"}

# ============================================================
# VIEWS
# ============================================================

def home(request):
    favorites = []
    history = []

    if request.user.is_authenticated:
        favorites = FavoriteCity.objects.filter(user=request.user)[:10]
        history = SearchHistory.objects.filter(user=request.user)[:5]

    context = {"favorites": favorites, "history": history}
    return render(request, "weatherapp/index.html", context)


def get_weather_ajax(request):
    city = request.GET.get("city")
    lat = request.GET.get("lat")
    lon = request.GET.get("lon")
    units = request.GET.get("units", "metric")

    if city:
        city = city.strip()

        if not city:
            return JsonResponse(
                {"success": False, "error": "Please enter a city name."},
                status=400,
            )

        data = get_weather_data(city=city, units=units)

    elif lat and lon:
        try:
            lat = float(lat)
            lon = float(lon)
        except (TypeError, ValueError):
            return JsonResponse(
                {"success": False, "error": "Invalid location coordinates."},
                status=400,
            )

        data = get_weather_data(lat=lat, lon=lon, units=units)

    else:
        data = get_weather_data(city="London", units=units)

    if not data:
        return JsonResponse(
            {"success": False, "error": "Unable to fetch weather data."},
            status=500,
        )

    if isinstance(data, dict) and "error" in data and "city" not in data:
        # Service failures are not "city not found". Return 503 for them.
        error_text = data["error"]
        status_code = 404 if "not found" in error_text.lower() else 503

        return JsonResponse(
            {"success": False, "error": error_text},
            status=status_code,
        )

    if request.user.is_authenticated:
        try:
            SearchHistory.objects.create(
                user=request.user,
                city=data["city"],
                country=data["country"],
            )
        except Exception as e:
            print(f"History save error: {e}")

    return JsonResponse({"success": True, "data": data})


@login_required
def add_favorite(request):
    if request.method == "POST":
        try:
            body = json.loads(request.body)
            city = body.get("city")
            country = body.get("country", "")

            if not city:
                return JsonResponse(
                    {"success": False, "error": "City is required."},
                    status=400,
                )

            fav, created = FavoriteCity.objects.get_or_create(
                user=request.user,
                city=city,
                defaults={"country": country},
            )

            return JsonResponse({"success": True, "created": created})

        except json.JSONDecodeError:
            return JsonResponse(
                {"success": False, "error": "Invalid request."},
                status=400,
            )

        except Exception as e:
            return JsonResponse(
                {"success": False, "error": str(e)},
                status=500,
            )

    return JsonResponse({"success": False}, status=400)


@login_required
def remove_favorite(request, fav_id):
    fav = get_object_or_404(FavoriteCity, id=fav_id, user=request.user)
    fav.delete()
    return redirect("favorites")


@login_required
def favorites_view(request):
    favs = FavoriteCity.objects.filter(user=request.user)
    return render(request, "weatherapp/favorites.html", {"favorites": favs})


def register_view(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created successfully!")
            return redirect("home")
    else:
        form = RegisterForm()

    return render(request, "weatherapp/register.html", {"form": form})


def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password,
        )

        if user:
            login(request, user)
            return redirect("home")

        messages.error(request, "Invalid credentials")

    return render(request, "weatherapp/login.html")


def logout_view(request):
    logout(request)
    return redirect("home")


# ============================================================
# TEMPORARY OPEN-METEO TEST
# ============================================================

def test_open_meteo(request):
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=51.5074"
        "&longitude=-0.1278"
        "&current=temperature_2m"
    )

    try:
        response = requests.get(url, timeout=15)

        return JsonResponse({
            "status": response.status_code,
            "response": response.text[:500],
        })

    except Exception as e:
        return JsonResponse(
            {
                "error": str(e),
                "type": type(e).__name__,
            },
            status=500,
        )
