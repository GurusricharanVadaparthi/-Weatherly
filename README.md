# 🌤️ Weatherly – Real-Time Weather Web Application

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-4.2-092E20?logo=django&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-ES6-F7DF1E?logo=javascript&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![OpenWeatherMap](https://img.shields.io/badge/OpenWeatherMap-API-EB6E4B?logo=openweathermap&logoColor=white)
![License](https://img.shields.io/badge/License-GPL--3.0-blue.svg)

**Weatherly** is a weather web application built with Django. It provides current weather conditions, multi-day forecasts, location-based weather information, and interactive visualizations with a responsive glassmorphism interface.

---

## 🔗 Live Demo

🌐 **Website:** [https://weatherly-b031.onrender.com](https://weatherly-b031.onrender.com)

---

## 🌟 Features

### 🔐 Authentication & Security
- User registration and login system
- Secure password hashing using PBKDF2-SHA256
- Session-based authentication
- CSRF protection on forms
- User-specific data isolation
- Django's built-in security middleware

### 🌦️ Real-Time Weather Data
- Current weather conditions for cities worldwide
- Real-time temperature and "feels like" temperature
- Humidity, pressure, visibility, and cloud coverage
- Wind speed with compass direction
- Sunrise and sunset times
- UV index and precipitation data

### 📅 Multi-Day Forecasts
- **10-day daily forecast** with detailed weather information
- **24-hour hourly forecast** with 3-hour intervals
- Minimum and maximum temperature for each day
- Precipitation probability
- Weather condition icons for each forecast period
- "Today" indicator with special highlighting

### 🌍 Location Services
- **Geolocation** to detect the user's current location
- **Multi-provider reverse geocoding** using BigDataCloud, OpenWeatherMap, and Nominatim (OSM)
- Support for cities across 200+ countries
- Fallback logic for improved reliability
- Latitude and longitude coordinate display

### 🕐 Real-Time Clock
- Live-updating clock based on the selected city's local timezone
- Automatic timezone detection
- Second-by-second clock updates
- Day and date display with 24-hour format
- Server-client time synchronization

### 🎨 Dynamic Time-Based UI
- **Morning** – 5 AM to 12 PM
- **Afternoon** – 12 PM to 5 PM
- **Sunset** – One hour before sunset
- **Night** – 30 minutes after sunset
- Automatic theme changes based on sunrise and sunset times
- Smooth 2-second background transitions

### ⛈️ Weather Animations
- **Rain** – Animated falling raindrops with cloud effects
- **Snow** – Animated snowflakes
- **Thunderstorm** – Lightning effects, screen flashes, and heavy rain
- **Clear Day** – Animated sun effect
- **Clear Night** – Moon and twinkling stars
- **Clouds** – Floating cloud animations
- **Mist/Fog** – Layered mist effects
- Weather-based animation detection

### 🌡️ Air Quality Index (AQI)
- European AQI standard integration
- Color-coded air quality levels
- PM2.5 and PM10 particulate matter data
- Real-time air quality updates

### 📊 Interactive Data Visualization
- Chart.js integration for temperature trends
- Dual-line chart for actual and "feels like" temperatures
- Custom tooltips with detailed weather information
- Responsive charts for different screen sizes
- Smooth chart animations and transitions

### 🔍 Search & Discovery
- City search with instant results
- Search history for logged-in users
- Last 5 searches stored for quick access
- Favorite cities management
- Quick access to previously searched cities
- Support for cities in native languages

### ⭐ Favorites Management
- Add and remove favorite cities
- User-specific favorites list
- Quick weather access for saved cities
- Persistent storage across sessions
- Dedicated favorites page

### 🌡️ Unit Conversion
- Toggle between Celsius (°C) and Fahrenheit (°F)
- Automatic temperature conversion
- Persistent unit preference
- Wind speed in m/s or mph
- Weather metrics update based on the selected unit

### 🌐 API Integration
- **OpenWeatherMap API** for weather and geocoding data
- **Open-Meteo API** for weather forecasts
- **BigDataCloud** for reverse geocoding
- **Nominatim (OSM)** as a fallback geocoding service
- Error handling with retry mechanisms
- 15-second request timeout with automatic retries

### 🎨 UI/UX Highlights
- **Glassmorphism Design** – Frosted-glass interface
- **Responsive Design** – Mobile-friendly layout
- **Time-Based Themes** – Automatic theme changes
- **Loading Animations** – Smooth spinners and transitions
- **Weather Icons** – Weather condition icons
- **AJAX-Based Search** – Search without full page reloads
- **Error Handling** – User-friendly error messages
- **Gradient Text Effects** – Styled typography

### 🔒 Data Management
- Django ORM for database operations
- Structured SQLite database
- Django's built-in authentication system
- CRUD operations for user data
- Session-based user tracking

---

## 🛠️ Tech Stack

| Category | Technology |
|----------|------------|
| **Backend** | Django 4.2, Python 3.13 |
| **Frontend** | HTML5, CSS3, JavaScript (ES6) |
| **Database** | SQLite 3 |
| **APIs** | OpenWeatherMap, Open-Meteo, BigDataCloud, Nominatim |
| **Charts** | Chart.js |
| **Icons** | Font Awesome 6 |
| **Fonts** | Google Fonts (Poppins) |
| **HTTP Library** | Requests with retry logic |
| **Authentication** | Django Authentication |

---

## 📦 Installation

### Prerequisites
- Python 3.10 or higher
- pip (Python package manager)
- Git
- OpenWeatherMap API key  
  Get your API key from [OpenWeatherMap](https://openweathermap.org/api)

### Setup Instructions

#### 1. Clone the repository
```bash
git clone https://github.com/GurusricharanVadaparthi/Weatherly.git
cd Weatherly
```

#### 2. Create and activate a virtual environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

#### 3. Install dependencies
```bash
pip install -r requirements.txt
```

#### 4. Configure environment variables
Create a `.env` file in the project root:
```env
SECRET_KEY=your-django-secret-key
DEBUG=True
OPENWEATHER_API_KEY=your-openweathermap-api-key
```

#### 5. Run migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

#### 6. Create a superuser (optional)
```bash
python manage.py createsuperuser
```

#### 7. Start the development server
```bash
python manage.py runserver
```

#### 8. Open the application
Visit: [http://127.0.0.1:8000](http://127.0.0.1:8000)

---

## 🚀 Usage

- Search for any city to view current weather and forecasts
- Click **My Location** to detect your current location
- Toggle between **°C** and **°F**
- Log in to save favorite cities and view search history
- Explore hourly and 10-day forecasts with interactive charts

---

## 👨‍💻 Author

**Guru Sri Charan Vadaparthi**

- 🌐 Live Demo: [https://weatherly-b031.onrender.com](https://weatherly-b031.onrender.com)
- 🐙 GitHub: [GurusricharanVadaparthi](https://github.com/GurusricharanVadaparthi)
- 💼 LinkedIn: [vgsc](https://linkedin.com/in/vgsc)

---

## 📝 License

This project is licensed under the **GPL-3.0 License**.

---

<p align="center">
  Made with ❤️ by <b>Guru Sri Charan Vadaparthi</b>
</p>

<p align="center">
  🌤️ <b>Weatherly</b> — Weather made simple and beautiful
</p>
