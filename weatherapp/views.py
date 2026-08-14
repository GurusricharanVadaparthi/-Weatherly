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

API_KEY = settings.OPENWEATHER_API_KEY

# ==========================================
# ROBUST REQUESTS SESSION WITH RETRY
# ==========================================
def create_session():
    """Create a requests session with retry logic."""
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    return session


http_session = create_session()
REQUEST_TIMEOUT = (10, 15)  # connect timeout, read timeout


def safe_get(url, timeout=REQUEST_TIMEOUT):
    """Safe API request wrapper with error handling."""
    try:
        response = http_session.get(url, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectTimeout:
        print(f"⏱️ Connection timeout: {url[:80]}...")
        return None
    except requests.exceptions.ReadTimeout:
        print(f"⏱️ Read timeout: {url[:80]}...")
        return None
    except requests.exceptions.ConnectionError:
        print(f"🌐 Connection error: {url[:80]}...")
        return None
    except requests.exceptions.HTTPError as e:
        print(f"🚫 HTTP error {e.response.status_code}: {url[:80]}...")
        return None
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return None


# ==========================================
# HELPER FUNCTIONS
# ==========================================
def get_wind_direction(degrees):
    """Convert wind degrees to compass direction."""
    directions = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE',
                  'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
    index = round(degrees / 22.5) % 16
    return directions[index]


def weather_code_to_owm(code, is_day=True):
    """Convert Open-Meteo weather code to OpenWeatherMap icon."""
    suffix = 'd' if is_day else 'n'
    mapping = {
        0: (f'01{suffix}', 'Clear', 'Clear sky'),
        1: (f'02{suffix}', 'Clouds', 'Mainly clear'),
        2: (f'03{suffix}', 'Clouds', 'Partly cloudy'),
        3: (f'04{suffix}', 'Clouds', 'Overcast'),
        45: (f'50{suffix}', 'Mist', 'Fog'),
        48: (f'50{suffix}', 'Mist', 'Depositing rime fog'),
        51: (f'09{suffix}', 'Drizzle', 'Light drizzle'),
        53: (f'09{suffix}', 'Drizzle', 'Moderate drizzle'),
        55: (f'09{suffix}', 'Drizzle', 'Dense drizzle'),
        56: (f'09{suffix}', 'Drizzle', 'Light freezing drizzle'),
        57: (f'09{suffix}', 'Drizzle', 'Dense freezing drizzle'),
        61: (f'10{suffix}', 'Rain', 'Slight rain'),
        63: (f'10{suffix}', 'Rain', 'Moderate rain'),
        65: (f'10{suffix}', 'Rain', 'Heavy rain'),
        66: (f'13{suffix}', 'Rain', 'Light freezing rain'),
        67: (f'13{suffix}', 'Rain', 'Heavy freezing rain'),
        71: (f'13{suffix}', 'Snow', 'Slight snow'),
        73: (f'13{suffix}', 'Snow', 'Moderate snow'),
        75: (f'13{suffix}', 'Snow', 'Heavy snow'),
        77: (f'13{suffix}', 'Snow', 'Snow grains'),
        80: (f'09{suffix}', 'Rain', 'Slight rain showers'),
        81: (f'09{suffix}', 'Rain', 'Moderate rain showers'),
        82: (f'09{suffix}', 'Rain', 'Violent rain showers'),
        85: (f'13{suffix}', 'Snow', 'Slight snow showers'),
        86: (f'13{suffix}', 'Snow', 'Heavy snow showers'),
        95: (f'11{suffix}', 'Thunderstorm', 'Thunderstorm'),
        96: (f'11{suffix}', 'Thunderstorm', 'Thunderstorm with slight hail'),
        99: (f'11{suffix}', 'Thunderstorm', 'Thunderstorm with heavy hail'),
    }
    return mapping.get(code, (f'01{suffix}', 'Clear', 'Unknown'))


# ==========================================
# MAIN WEATHER FUNCTION (Uses Open-Meteo)
# ==========================================
def get_weather_data(city=None, lat=None, lon=None, units='metric'):
    """Fetch weather using Open-Meteo (more accurate, matches Google Weather)."""
    try:
        # ==========================================
        # STEP 1: GET COORDINATES
        # ==========================================
        if city:
            # Try Open-Meteo geocoding first (free, no key)
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=en&format=json"
            geo_res = safe_get(geo_url)
            
            if geo_res and geo_res.get('results'):
                result = geo_res['results'][0]
                lat = result['latitude']
                lon = result['longitude']
                city_name = result.get('name', city)
                country = result.get('country_code', '')
            else:
                # Fallback to OpenWeatherMap geocoding
                if API_KEY:
                    geo_url2 = f"https://api.openweathermap.org/geo/1.0/direct?q={city}&limit=1&appid={API_KEY}"
                    geo_res2 = safe_get(geo_url2)
                    if not geo_res2:
                        return {'error': f'City "{city}" not found or network issue.'}
                    lat = geo_res2[0]['lat']
                    lon = geo_res2[0]['lon']
                    city_name = geo_res2[0].get('name', city)
                    country = geo_res2[0].get('country', '')
                else:
                    return {'error': f'City "{city}" not found.'}
        else:
            # Reverse geocoding with MULTIPLE fallbacks
            city_name = None
            country = ''
            
            # Try 1: BigDataCloud (free, no API key, very accurate)
            try:
                bdc_url = f"https://api.bigdatacloud.net/data/reverse-geocode-client?latitude={lat}&longitude={lon}&localityLanguage=en"
                bdc_res = safe_get(bdc_url)
                if bdc_res:
                    city_name = (
                        bdc_res.get('city') or 
                        bdc_res.get('locality') or 
                        bdc_res.get('principalSubdivision') or
                        bdc_res.get('countryName')
                    )
                    country = bdc_res.get('countryCode', '')
            except Exception as e:
                print(f"BigDataCloud failed: {e}")
            
            # Try 2: OpenWeatherMap reverse geocoding
            if not city_name and API_KEY:
                try:
                    owm_url = f"https://api.openweathermap.org/geo/1.0/reverse?lat={lat}&lon={lon}&limit=1&appid={API_KEY}"
                    owm_res = safe_get(owm_url)
                    if owm_res and len(owm_res) > 0:
                        city_name = owm_res[0].get('name')
                        country = owm_res[0].get('country', country)
                except Exception as e:
                    print(f"OWM reverse geo failed: {e}")
            
            # Try 3: Nominatim (OpenStreetMap - free)
            if not city_name:
                try:
                    nom_url = f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lon}&format=json"
                    headers = {'User-Agent': 'WeatherPro/1.0'}
                    nom_response = http_session.get(nom_url, timeout=REQUEST_TIMEOUT, headers=headers)
                    if nom_response.status_code == 200:
                        nom_data = nom_response.json()
                        addr = nom_data.get('address', {})
                        city_name = (
                            addr.get('city') or 
                            addr.get('town') or 
                            addr.get('village') or 
                            addr.get('suburb') or
                            addr.get('county') or
                            addr.get('state')
                        )
                        country = addr.get('country_code', country).upper()
                except Exception as e:
                    print(f"Nominatim failed: {e}")
            
            # Final fallback
            if not city_name:
                city_name = f"Location ({round(lat, 2)}, {round(lon, 2)})"
            if not country:
                country = ''

        # ==========================================
        # STEP 2: GET WEATHER FROM OPEN-METEO
        # (More accurate - matches Google Weather)
        # ==========================================
        temp_unit = 'celsius' if units == 'metric' else 'fahrenheit'
        wind_unit = 'ms' if units == 'metric' else 'mph'
        
        om_url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,"
            f"is_day,precipitation,rain,showers,snowfall,weather_code,"
            f"cloud_cover,pressure_msl,surface_pressure,wind_speed_10m,"
            f"wind_direction_10m,wind_gusts_10m"
            f"&daily=weather_code,temperature_2m_max,temperature_2m_min,"
            f"apparent_temperature_max,apparent_temperature_min,"
            f"precipitation_sum,precipitation_probability_max,"
            f"wind_speed_10m_max,sunrise,sunset,uv_index_max"
            f"&hourly=temperature_2m,apparent_temperature,weather_code,"
            f"precipitation_probability,wind_speed_10m,relative_humidity_2m,visibility"
            f"&temperature_unit={temp_unit}"
            f"&wind_speed_unit={wind_unit}"
            f"&timezone=auto"
            f"&forecast_days=10"
            f"&models=best_match"
        )
        om_data = safe_get(om_url)
        
        if not om_data or 'current' not in om_data:
            return {'error': 'Unable to fetch weather data. Please try again.'}

        current = om_data['current']
        
        # ==========================================
        # STEP 3: AIR QUALITY (Open-Meteo)
        # ==========================================
        aqi_url = (
            f"https://air-quality-api.open-meteo.com/v1/air-quality?"
            f"latitude={lat}&longitude={lon}"
            f"&current=european_aqi,us_aqi,pm10,pm2_5"
        )
        aqi_data = safe_get(aqi_url) or {}

        # ==========================================
        # PROCESS CURRENT WEATHER
        # ==========================================
        weather_code = current.get('weather_code', 0)
        is_day = bool(current.get('is_day', 1))
        icon, main, description = weather_code_to_owm(weather_code, is_day=is_day)

        # ==========================================
        # UNIVERSAL RAIN/SNOW DETECTION
        # ==========================================
        precipitation = current.get('precipitation', 0) or 0
        rain_amount = current.get('rain', 0) or 0
        showers_amount = current.get('showers', 0) or 0
        snowfall_amount = current.get('snowfall', 0) or 0
        cloud_cover = current.get('cloud_cover', 0) or 0
        humidity = current.get('relative_humidity_2m', 0) or 0
        total_rain = precipitation + rain_amount + showers_amount

        # Analyze NEXT 6 HOURS for precipitation patterns
        next_hours_pop_max = 0
        next_hours_pop_avg = 0
        next_hours_pops = []

        try:
            if 'hourly' in om_data:
                current_hour_temp = datetime.datetime.now().hour
                h = om_data['hourly']
                pops = h.get('precipitation_probability', [])
                
                for i in range(current_hour_temp, min(current_hour_temp + 6, len(pops))):
                    if i < len(pops) and pops[i] is not None:
                        pop_val = pops[i] or 0
                        next_hours_pops.append(pop_val)
                        next_hours_pop_max = max(next_hours_pop_max, pop_val)
                
                if next_hours_pops:
                    next_hours_pop_avg = sum(next_hours_pops) / len(next_hours_pops)
        except Exception as e:
            print(f"Hourly analysis error: {e}")

        # Get TODAY's precipitation from daily forecast
        today_pop = 0
        today_precip = 0
        try:
            if 'daily' in om_data:
                today_pop = om_data['daily'].get('precipitation_probability_max', [0])[0] or 0
                today_precip = om_data['daily'].get('precipitation_sum', [0])[0] or 0
        except:
            pass

        print(f"🌧️ ===== WEATHER DETECTION =====")
        print(f"   Code: {weather_code} → {main}")
        print(f"   Rain: {total_rain}mm | Snow: {snowfall_amount}cm")
        print(f"   Clouds: {cloud_cover}% | Humidity: {humidity}%")
        print(f"   Next 6hrs POP: max={next_hours_pop_max}%, avg={round(next_hours_pop_avg)}%")
        print(f"   Today POP: {today_pop}% | Today precip: {today_precip}mm")

        # ==========================================
        # UNIVERSAL DETECTION LOGIC
        # ==========================================
        is_raining = False
        is_snowing = False

        # SNOW DETECTION
        if snowfall_amount > 0:
            main = 'Snow'
            description = 'Heavy snow' if snowfall_amount > 2 else 'Light snow'
            is_snowing = True
            print(f"❄️ SNOW detected")

        else:
            rain_reasons = []
            
            if total_rain > 0:
                rain_reasons.append(f"current rain: {total_rain}mm")
            
            if today_precip > 0.5:
                rain_reasons.append(f"today forecast: {today_precip}mm")
            
            if next_hours_pop_max >= 50:
                rain_reasons.append(f"next hrs POP: {next_hours_pop_max}%")
            
            if today_pop >= 60:
                rain_reasons.append(f"today POP: {today_pop}%")
            
            rain_codes = [51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82]
            drizzle_codes = [51, 53, 55, 56, 57]
            
            if weather_code in rain_codes:
                rain_reasons.append(f"code {weather_code}")
            
            if weather_code == 3 and humidity >= 75 and next_hours_pop_max >= 30:
                rain_reasons.append(f"overcast+humid+POP")
            
            if humidity >= 85 and cloud_cover >= 85 and next_hours_pop_avg >= 25:
                rain_reasons.append(f"tropical pattern")
            
            if next_hours_pop_avg >= 40:
                rain_reasons.append(f"avg POP high")
            
            if rain_reasons:
                is_raining = True
                
                if weather_code in [65, 82] or total_rain > 4 or today_precip > 10:
                    main = 'Rain'
                    description = 'Heavy rain'
                    icon = f'10{"d" if is_day else "n"}'
                elif weather_code in [63, 81] or total_rain > 1 or today_precip > 3:
                    main = 'Rain'
                    description = 'Moderate rain'
                    icon = f'10{"d" if is_day else "n"}'
                elif weather_code in drizzle_codes or total_rain > 0:
                    main = 'Drizzle'
                    description = 'Light rain'
                    icon = f'09{"d" if is_day else "n"}'
                else:
                    main = 'Rain'
                    description = 'Rain expected'
                    icon = f'10{"d" if is_day else "n"}'
                
                print(f"🌧️ RAIN DETECTED! Reasons: {', '.join(rain_reasons)}")

        print(f"🌧️ Final: {main} - {description}")
        print(f"===============================")

        # Visibility (from hourly - current hour)
        current_hour = datetime.datetime.now().hour
        visibility = 10
        try:
            if 'hourly' in om_data and 'visibility' in om_data['hourly']:
                vis = om_data['hourly']['visibility'][current_hour]
                if vis:
                    visibility = round(vis / 1000, 1)
        except:
            visibility = 10
        visibility = 10
        try:
            if 'hourly' in om_data and 'visibility' in om_data['hourly']:
                vis = om_data['hourly']['visibility'][current_hour]
                if vis:
                    visibility = round(vis / 1000, 1)
        except:
            visibility = 10

        # ==========================================
        # PROCESS 10-DAY FORECAST
        # ==========================================
        daily_list = []
        real_temp_min = current['temperature_2m']
        real_temp_max = current['temperature_2m']
        sunrise = "06:00"
        sunset = "18:00"
        
        if 'daily' in om_data:
            daily = om_data['daily']
            for i in range(min(10, len(daily.get('time', [])))):
                try:
                    date_obj = datetime.datetime.strptime(daily['time'][i], '%Y-%m-%d')
                    day_weather_code = daily['weather_code'][i]
                    d_icon, d_main, d_desc = weather_code_to_owm(day_weather_code, is_day=True)
                    
                    daily_list.append({
                        'date': daily['time'][i],
                        'day': date_obj.strftime('%a'),
                        'day_full': date_obj.strftime('%A'),
                        'day_short': date_obj.strftime('%b %d'),
                        'temp_min': round(daily['temperature_2m_min'][i]),
                        'temp_max': round(daily['temperature_2m_max'][i]),
                        'temp_avg': round((daily['temperature_2m_min'][i] + daily['temperature_2m_max'][i]) / 2),
                        'feels_max': round(daily['apparent_temperature_max'][i]),
                        'feels_min': round(daily['apparent_temperature_min'][i]),
                        'icon': d_icon,
                        'main': d_main,
                        'description': d_desc,
                        'precipitation': round(daily['precipitation_sum'][i] or 0, 1),
                        'pop': daily['precipitation_probability_max'][i] or 0,
                        'wind': round(daily['wind_speed_10m_max'][i] or 0, 1),
                        'uv': daily['uv_index_max'][i] or 0,
                        'is_today': i == 0,
                        'is_forecast': i >= 5,
                    })
                except (KeyError, TypeError, IndexError) as e:
                    print(f"Error day {i}: {e}")
                    continue
            
            if daily_list:
                real_temp_min = daily_list[0]['temp_min']
                real_temp_max = daily_list[0]['temp_max']
            else:
                real_temp_min = round(current['temperature_2m'])
                real_temp_max = round(current['temperature_2m'])
            
            try:
                sunrise_dt = datetime.datetime.fromisoformat(daily['sunrise'][0])
                sunset_dt = datetime.datetime.fromisoformat(daily['sunset'][0])
                sunrise = sunrise_dt.strftime('%H:%M')
                sunset = sunset_dt.strftime('%H:%M')
            except:
                pass

        # ==========================================
        # HOURLY FORECAST
        # ==========================================
        hourly = []
        if 'hourly' in om_data:
            h = om_data['hourly']
            try:
                for i in range(current_hour, min(current_hour + 24, len(h['time']))):
                    time_obj = datetime.datetime.fromisoformat(h['time'][i])
                    h_code = h['weather_code'][i]
                    h_is_day = 6 <= time_obj.hour <= 18
                    h_icon, _, _ = weather_code_to_owm(h_code, is_day=h_is_day)
                    
                    hourly.append({
                        'time': time_obj.strftime('%H:%M'),
                        'temp': round(h['temperature_2m'][i]),
                        'feels_like': round(h['apparent_temperature'][i]),
                        'icon': h_icon,
                        'humidity': h['relative_humidity_2m'][i],
                        'wind': round(h['wind_speed_10m'][i] or 0, 1),
                        'pop': h['precipitation_probability'][i] or 0,
                    })
                hourly = hourly[:8]
            except Exception as e:
                print(f"Hourly error: {e}")

        # ==========================================
        # AIR QUALITY
        # ==========================================
        aqi_value = None
        aqi_label = 'N/A'
        aqi_color = '#888'
        
        if aqi_data.get('current'):
            eu_aqi = aqi_data['current'].get('european_aqi')
            if eu_aqi is not None:
                if eu_aqi <= 20:
                    aqi_value = 1
                    aqi_label = 'Good'
                    aqi_color = '#51cf66'
                elif eu_aqi <= 40:
                    aqi_value = 2
                    aqi_label = 'Fair'
                    aqi_color = '#94d82d'
                elif eu_aqi <= 60:
                    aqi_value = 3
                    aqi_label = 'Moderate'
                    aqi_color = '#ffd43b'
                elif eu_aqi <= 80:
                    aqi_value = 4
                    aqi_label = 'Poor'
                    aqi_color = '#ff922b'
                else:
                    aqi_value = 5
                    aqi_label = 'Very Poor'
                    aqi_color = '#ff6b6b'

        # ==========================================
        # LOCAL TIME
        # ==========================================
        # Get UTC offset in seconds from Open-Meteo response
        utc_offset_seconds = om_data.get('utc_offset_seconds', 0)
        timezone_name = om_data.get('timezone', 'UTC')

        # Current UTC time (server time - always accurate)
        utc_now = datetime.datetime.utcnow()

        # City's local time = UTC + offset
        city_local_time = utc_now + datetime.timedelta(seconds=utc_offset_seconds)
        local_time = city_local_time.strftime('%A, %B %d — %H:%M')
        local_hour = city_local_time.hour

        print(f"🕐 City: {city_name} | Timezone: {timezone_name} | Offset: {utc_offset_seconds}s | Local time: {city_local_time}")

        is_daytime = is_day
        
       # ==========================================
        # SMART TIME PERIOD (based on actual sunrise/sunset)
        # ==========================================
        try:
            # Parse sunrise/sunset times (they're in HH:MM format)
            sunrise_hour = int(sunrise.split(':')[0])
            sunrise_min = int(sunrise.split(':')[1])
            sunset_hour = int(sunset.split(':')[0])
            sunset_min = int(sunset.split(':')[1])
            
            # Convert to total minutes for accurate comparison
            current_minutes = local_hour * 60 + city_local_time.minute
            sunrise_minutes = sunrise_hour * 60 + sunrise_min
            sunset_minutes = sunset_hour * 60 + sunset_min
            
            # Define transition windows
            dawn_start = sunrise_minutes - 30      # 30 min before sunrise
            morning_end = sunrise_minutes + 240    # 4 hrs after sunrise (morning window)
            sunset_start = sunset_minutes - 60     # 1 hr before sunset (golden hour)
            night_start = sunset_minutes + 30      # 30 min after sunset (dusk end)
            
            # Determine time period based on ACTUAL sun position
            if current_minutes < dawn_start or current_minutes >= night_start:
                # 🌙 NIGHT - Sun is down (30 min after sunset until 30 min before sunrise)
                time_period = 'night'
            elif dawn_start <= current_minutes < morning_end:
                # 🌅 MORNING - From dawn to a few hours after sunrise
                time_period = 'morning'
            elif morning_end <= current_minutes < sunset_start:
                # ☀️ AFTERNOON - Mid-day
                time_period = 'afternoon'
            else:
                # 🌇 SUNSET - Golden hour before sunset
                time_period = 'sunset'
            
            print(f"🕐 Time: {local_hour:02d}:{city_local_time.minute:02d} | Sunrise: {sunrise} | Sunset: {sunset} | Period: {time_period}")
            
        except Exception as e:
            print(f"Time period error: {e}, using fallback")
            # Fallback to hour-based logic
            if 5 <= local_hour < 12:
                time_period = 'morning'
            elif 12 <= local_hour < 17:
                time_period = 'afternoon'
            elif 17 <= local_hour < 20:
                time_period = 'sunset'
            else:
                time_period = 'night'

        return {
            'city': city_name,
            'country': country,
            'lat': lat,
            'lon': lon,
            'temp': round(current['temperature_2m']),
            'feels_like': round(current['apparent_temperature']),
            'temp_min': real_temp_min,
            'temp_max': real_temp_max,
            'humidity': current['relative_humidity_2m'],
            'pressure': round(current.get('pressure_msl', 1013)),
            'visibility': visibility,
            'wind_speed': round(current['wind_speed_10m'], 1),
            'wind_deg': current.get('wind_direction_10m', 0),
            'wind_direction': get_wind_direction(current.get('wind_direction_10m', 0)),
            'wind_gusts': round(current.get('wind_gusts_10m', 0), 1),
            'cloudiness': current.get('cloud_cover', 0),
            'precipitation': round(current.get('precipitation', 0), 1),
            'description': description,
            'icon': icon,
            'main': main,
            'sunrise': sunrise,
            'sunset': sunset,
            'aqi': aqi_value,
            'aqi_label': aqi_label,
            'aqi_color': aqi_color,
            'daily': daily_list,
            'hourly': hourly,
            'day': local_time,
            'local_hour': local_hour,
            'is_daytime': is_daytime,
            'time_period': time_period,
            'units': units,
            'data_source': 'Open-Meteo (ECMWF)',
            'timezone': om_data.get('timezone', 'UTC'),
            'timezone_offset_seconds': om_data.get('utc_offset_seconds', 0),
            'current_time_iso': current.get('time', ''),
            
            # ✅ ADD THESE for rain animation
            'rain_amount': round(total_rain, 2),
            'snow_amount': round(snowfall_amount, 2),
            'is_raining': is_raining,
            'is_snowing': is_snowing,
            'humidity_val': humidity,
            'cloud_cover': cloud_cover,
            'pop_max_6h': next_hours_pop_max,
            'pop_avg_6h': round(next_hours_pop_avg),
            'today_pop': today_pop,
            'today_precip': round(today_precip, 1),
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {'error': f'Something went wrong: {str(e)}'}


# ==========================================
# VIEWS
# ==========================================
def home(request):
    """Main page."""
    favorites = []
    history = []
    if request.user.is_authenticated:
        favorites = FavoriteCity.objects.filter(user=request.user)[:10]
        history = SearchHistory.objects.filter(user=request.user)[:5]

    context = {
        'favorites': favorites,
        'history': history,
    }
    return render(request, 'weatherapp/index.html', context)


def get_weather_ajax(request):
    """AJAX endpoint to fetch weather."""
    city = request.GET.get('city')
    lat = request.GET.get('lat')
    lon = request.GET.get('lon')
    units = request.GET.get('units', 'metric')

    if city:
        data = get_weather_data(city=city, units=units)
    elif lat and lon:
        data = get_weather_data(lat=lat, lon=lon, units=units)
    else:
        data = get_weather_data(city='London', units=units)

    if not data:
        return JsonResponse({'success': False, 'error': 'Unable to fetch weather data.'}, status=500)
    
    if isinstance(data, dict) and 'error' in data and 'city' not in data:
        return JsonResponse({'success': False, 'error': data['error']}, status=404)

    if request.user.is_authenticated:
        try:
            SearchHistory.objects.create(user=request.user, city=data['city'], country=data['country'])
        except Exception as e:
            print(f"History save error: {e}")

    return JsonResponse({'success': True, 'data': data})


@login_required
def add_favorite(request):
    if request.method == 'POST':
        body = json.loads(request.body)
        city = body.get('city')
        country = body.get('country', '')
        fav, created = FavoriteCity.objects.get_or_create(
            user=request.user, city=city, defaults={'country': country}
        )
        return JsonResponse({'success': True, 'created': created})
    return JsonResponse({'success': False}, status=400)


@login_required
def remove_favorite(request, fav_id):
    fav = get_object_or_404(FavoriteCity, id=fav_id, user=request.user)
    fav.delete()
    return redirect('favorites')


@login_required
def favorites_view(request):
    favs = FavoriteCity.objects.filter(user=request.user)
    return render(request, 'weatherapp/favorites.html', {'favorites': favs})


def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Account created successfully!')
            return redirect('home')
    else:
        form = RegisterForm()
    return render(request, 'weatherapp/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('home')
        messages.error(request, 'Invalid credentials')
    return render(request, 'weatherapp/login.html')


def logout_view(request):
    logout(request)
    return redirect('home')