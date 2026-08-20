// ============================================
// REAL-TIME CLOCK
// ============================================
let clockInterval = null;
let cityUtcOffsetMs = 0;
let serverTimeDelta = 0;

function startRealTimeClock(offsetSeconds, serverUtcMs) {
    if (clockInterval) clearInterval(clockInterval);
    
    cityUtcOffsetMs = (offsetSeconds || 0) * 1000;
    
    if (serverUtcMs) {
        serverTimeDelta = serverUtcMs - Date.now();
    } else {
        serverTimeDelta = 0;
    }
    
    console.log('🕐 Clock started:', {
        offsetSeconds,
        offsetHours: offsetSeconds / 3600,
        serverDelta: serverTimeDelta + 'ms'
    });
    
    updateClock();
    clockInterval = setInterval(updateClock, 1000);
}

function updateClock() {
    const nowUtcMs = Date.now() + serverTimeDelta;
    const cityTimeMs = nowUtcMs + cityUtcOffsetMs;
    const cityDate = new Date(cityTimeMs);
    
    const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    const months = ['January', 'February', 'March', 'April', 'May', 'June',
                   'July', 'August', 'September', 'October', 'November', 'December'];
    
    const dayName = days[cityDate.getUTCDay()];
    const monthName = months[cityDate.getUTCMonth()];
    const date = cityDate.getUTCDate();
    const hours24 = cityDate.getUTCHours();
    const minutes = String(cityDate.getUTCMinutes()).padStart(2, '0');
    const seconds = String(cityDate.getUTCSeconds()).padStart(2, '0');
    
    const period = hours24 >= 12 ? 'PM' : 'AM';
    const hours24Display = String(hours24).padStart(2, '0');
    
    const dateTimeEl = document.getElementById('dateTime');
    if (dateTimeEl) {
        dateTimeEl.innerHTML = `
            <span class="date-text">${dayName}, ${monthName} ${date}</span>
            <span class="time-text">
                ${hours24Display}:${minutes}<span class="seconds">:${seconds}</span>
                <span class="ampm">${period}</span>
            </span>
        `;
    }
    
    // Auto-update background based on real hour AND minute
    updateTimeBackground(hours24, cityDate.getUTCMinutes());
}

// Store sunrise/sunset globally
let citySunrise = null; // in minutes from midnight
let citySunset = null;

function updateTimeBackground(hour, minute = 0) {
    let newPeriod;
    
    // If we don't have sunrise/sunset, fallback to hour-based
    if (citySunrise === null || citySunset === null) {
        if (hour >= 5 && hour < 12) newPeriod = 'morning';
        else if (hour >= 12 && hour < 17) newPeriod = 'afternoon';
        else if (hour >= 17 && hour < 20) newPeriod = 'sunset';
        else newPeriod = 'night';
    } else {
        // Smart calculation using ACTUAL sunrise/sunset
        const currentMinutes = hour * 60 + minute;
        const dawnStart = citySunrise - 30;
        const morningEnd = citySunrise + 240;   // 4 hours after sunrise
        const sunsetStart = citySunset - 60;    // 1 hour before sunset
        const nightStart = citySunset + 30;     // 30 min after sunset
        
        if (currentMinutes < dawnStart || currentMinutes >= nightStart) {
            newPeriod = 'night';       // 🌙 Sun is down
        } else if (currentMinutes < morningEnd) {
            newPeriod = 'morning';     // 🌅 Blue hour
        } else if (currentMinutes < sunsetStart) {
            newPeriod = 'afternoon';   // ☀️ Whitish
        } else {
            newPeriod = 'sunset';      // 🌇 Orange (golden hour)
        }
    }
    
    const currentMatch = document.body.className.match(/time-(\w+)/);
    if (!currentMatch || currentMatch[1] !== newPeriod) {
        document.body.classList.remove(
            'time-morning', 'time-afternoon', 'time-sunset',
            'time-night', 'time-dawn', 'time-day', 'time-dusk'
        );
        document.body.classList.add(`time-${newPeriod}`);
        console.log('🎨 Period changed to:', newPeriod);
    }
}

// ============================================
// WEATHER LOGIC
// ============================================
let currentUnit = 'metric';
let currentCity = '';
let currentCountry = '';
let tempChart = null;

const form = document.getElementById('searchForm');
const cityInput = document.getElementById('cityInput');
const locateBtn = document.getElementById('locateBtn');
const loader = document.getElementById('loader');
const weatherContent = document.getElementById('weatherContent');
const unitBtns = document.querySelectorAll('.unit-btn');

form?.addEventListener('submit', e => {
    e.preventDefault();
    const city = cityInput.value.trim();
    if (city) fetchWeather({ city });
});

locateBtn?.addEventListener('click', () => {
    if (!navigator.geolocation) return alert('Geolocation not supported');
    loader.classList.remove('hidden');
    navigator.geolocation.getCurrentPosition(
        pos => fetchWeather({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
        () => { loader.classList.add('hidden'); alert('Location access denied'); }
    );
});

unitBtns.forEach(btn => btn.addEventListener('click', () => {
    unitBtns.forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    currentUnit = btn.dataset.unit;
    if (currentCity) fetchWeather({ city: currentCity });
}));

document.querySelectorAll('.quick-city').forEach(link => {
    link.addEventListener('click', e => {
        e.preventDefault();
        fetchWeather({ city: link.dataset.city });
    });
});

// URL param support
const urlParams = new URLSearchParams(window.location.search);
if (urlParams.get('city')) fetchWeather({ city: urlParams.get('city') });
else fetchWeather({ city: 'London' });

async function fetchWeather({ city, lat, lon }) {
    loader.classList.remove('hidden');
    weatherContent.classList.add('hidden');
    hideError();
    
    const params = new URLSearchParams({ units: currentUnit });
    if (city) params.append('city', city);
    if (lat) { params.append('lat', lat); params.append('lon', lon); }
    
    try {
        const res = await fetch(`/api/weather/?${params}`);
        const json = await res.json();
        
        console.log('📥 API Response:', json);
        
        if (json.success) {
            renderWeather(json.data);
        } else {
            showError(json.error || 'City not found!');
        }
    } catch (err) {
        console.error('❌ Fetch error:', err);
        showError('Network error. Please check your internet connection.');
    } finally {
        loader.classList.add('hidden');
    }
}

function showError(msg) {
    let errorEl = document.getElementById('errorMsg');
    if (!errorEl) {
        errorEl = document.createElement('div');
        errorEl.id = 'errorMsg';
        errorEl.className = 'error-banner';
        document.querySelector('.container').insertBefore(errorEl, document.getElementById('loader'));
    }
    errorEl.innerHTML = `<i class="fa-solid fa-triangle-exclamation"></i> ${msg}`;
    errorEl.classList.remove('hidden');
    setTimeout(() => hideError(), 5000);
}

function hideError() {
    const errorEl = document.getElementById('errorMsg');
    if (errorEl) errorEl.classList.add('hidden');
}

function renderWeather(d) {
    try {
        console.log('🎨 Rendering weather for:', d.city);
        
        currentCity = d.city;
        currentCountry = d.country;
        const unitSymbol = d.units === 'metric' ? '°C' : '°F';
        const speedUnit = d.units === 'metric' ? 'm/s' : 'mph';

        // City name
        const cityEl = document.getElementById('cityName');
        if (cityEl) cityEl.textContent = `${d.city}${d.country ? ', ' + d.country : ''}`;
        
        // Real-time clock
        startRealTimeClock(d.timezone_offset_seconds, d.server_utc_timestamp);

        // Save sunrise/sunset for smart background switching
        if (d.sunrise && d.sunset) {
            const [srH, srM] = d.sunrise.split(':').map(Number);
            const [ssH, ssM] = d.sunset.split(':').map(Number);
            citySunrise = srH * 60 + srM;
            citySunset = ssH * 60 + ssM;
            console.log('🌅 Sunrise:', d.sunrise, '| 🌇 Sunset:', d.sunset);
        }
        
        // Weather Icon
        const iconEl = document.getElementById('weatherIcon');
        if (iconEl) iconEl.src = `https://openweathermap.org/img/wn/${d.icon}@4x.png`;
        
        // Temperature
        const tempEl = document.getElementById('temperature');
        if (tempEl) tempEl.textContent = `${d.temp}${unitSymbol}`;
        
        const descEl = document.getElementById('description');
        if (descEl) descEl.textContent = d.description;
        
        const feelsEl = document.getElementById('feelsLike');
        if (feelsEl) feelsEl.textContent = `Feels like ${d.feels_like}${unitSymbol}`;
        
        // Details
        setText('humidity', `${d.humidity}%`);
        setText('wind', `${d.wind_speed} ${speedUnit} ${d.wind_direction || ''}`);
        setText('pressure', `${d.pressure} hPa`);
        setText('visibility', `${d.visibility} km`);
        setText('sunrise', d.sunrise);
        setText('sunset', d.sunset);
        
        // AQI with color
        const aqiEl = document.getElementById('aqi');
        if (aqiEl) {
            aqiEl.textContent = d.aqi_label;
            aqiEl.style.color = d.aqi_color;
        }
        
        // Max/Min
        const maxminEl = document.getElementById('maxmin');
        if (maxminEl) {
            maxminEl.innerHTML =
                `<span style="color:#ff6b6b;">↑ ${d.temp_max}${unitSymbol}</span> / ` +
                `<span style="color:#4dabf7;">↓ ${d.temp_min}${unitSymbol}</span>`;
        }

        // Hourly Forecast
        const hourlyEl = document.getElementById('hourlyForecast');
        if (hourlyEl && d.hourly && d.hourly.length > 0) {
            hourlyEl.innerHTML = d.hourly.map(h => `
                <div class="hourly-item">
                    <p class="hour-time">${h.time}</p>
                    <img src="https://openweathermap.org/img/wn/${h.icon}@2x.png" alt="weather">
                    <strong>${h.temp}${unitSymbol}</strong>
                    ${h.pop > 0 ? `<p class="pop"><i class="fa-solid fa-droplet"></i> ${h.pop}%</p>` : ''}
                </div>`).join('');
        }

        // 10-Day Forecast
        const dailyEl = document.getElementById('dailyForecast');
        if (dailyEl && d.daily && d.daily.length > 0) {
            dailyEl.innerHTML = d.daily.map((day, index) => `
                <div class="daily-item ${day.is_today ? 'today' : ''} ${day.is_forecast ? 'extended' : ''}">
                    ${day.is_forecast ? '<span class="extended-badge">Extended</span>' : ''}
                    <p class="day">${day.is_today ? 'Today' : day.day_full}</p>
                    <p style="font-size:0.7rem; color:var(--text-secondary);">${day.day_short}</p>
                    <img src="https://openweathermap.org/img/wn/${day.icon}@2x.png" alt="weather">
                    <p class="desc">${day.description}</p>
                    <div class="temps">
                        <span class="temp-max"><i class="fa-solid fa-arrow-up"></i> ${day.temp_max}${unitSymbol}</span>
                        <span class="temp-min"><i class="fa-solid fa-arrow-down"></i> ${day.temp_min}${unitSymbol}</span>
                    </div>
                    <div class="day-extra">
                        <span><i class="fa-solid fa-droplet"></i> ${day.pop}%</span>
                        <span><i class="fa-solid fa-wind"></i> ${day.wind}</span>
                    </div>
                    ${day.uv ? `<div style="margin-top:0.3rem; font-size:0.7rem;"><i class="fa-solid fa-sun" style="color:#ffd700;"></i> UV ${Math.round(day.uv)}</div>` : ''}
                </div>`).join('');
        }

        // Chart
        if (d.hourly && d.hourly.length > 0) {
            drawChart(d.hourly, unitSymbol);
        }

        // Weather background + animations
        document.body.className = '';
        document.body.classList.add(`weather-${d.main.toLowerCase()}`);
        if (d.time_period) {
            document.body.classList.add(`time-${d.time_period}`);
        }
        
        if (typeof createWeatherEffect === 'function') {
            createWeatherEffect(d.main, d.icon, d.is_daytime);
        }

        // Show weather content
        weatherContent.classList.remove('hidden');
        console.log('✅ Weather rendered successfully');
    } catch (err) {
        console.error('❌ Render error:', err);
        showError('Error displaying weather data. Check console for details.');
    }
}

function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
}

function drawChart(hourly, unit) {
    const canvas = document.getElementById('tempChart');
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    if (tempChart) tempChart.destroy();

    const temps = hourly.map(h => h.temp);
    const feels = hourly.map(h => h.feels_like);
    const maxTemp = Math.max(...temps);
    const minTemp = Math.min(...temps);

    tempChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: hourly.map(h => h.time),
            datasets: [
                {
                    label: `Temperature (${unit})`,
                    data: temps,
                    borderColor: '#ffd700',
                    backgroundColor: 'rgba(255, 215, 0, 0.2)',
                    tension: 0.4,
                    fill: true,
                    pointRadius: 6,
                    pointBackgroundColor: '#ffd700',
                },
                {
                    label: `Feels Like (${unit})`,
                    data: feels,
                    borderColor: '#ff6b6b',
                    borderDash: [5, 5],
                    tension: 0.4,
                    fill: false,
                    pointRadius: 4,
                }
            ]
        },
        options: {
            responsive: true,
            plugins: {
                legend: { labels: { color: '#fff' } }
            },
            scales: {
                x: {
                    ticks: { color: '#fff' },
                    grid: { color: 'rgba(255,255,255,0.1)' }
                },
                y: {
                    ticks: { color: '#fff' },
                    grid: { color: 'rgba(255,255,255,0.1)' },
                    suggestedMin: minTemp - 3,
                    suggestedMax: maxTemp + 3,
                }
            }
        }
    });
}

// Add favorite
document.getElementById('favBtn')?.addEventListener('click', async () => {
    if (!currentCity) return;
    const csrfToken = document.cookie.split('; ')
        .find(r => r.startsWith('csrftoken='))?.split('=')[1];
    const res = await fetch('/favorites/add/', {
        method: 'POST',
        headers: { 
            'Content-Type': 'application/json', 
            'X-CSRFToken': csrfToken 
        },
        body: JSON.stringify({ city: currentCity, country: currentCountry })
    });
    const data = await res.json();
    if (data.success) {
        alert(data.created ? 'Added to favorites!' : 'Already in favorites');
    }
});

// Grid/List view toggle
document.addEventListener('click', (e) => {
    if (e.target.closest('.view-btn')) {
        const btn = e.target.closest('.view-btn');
        const view = btn.dataset.view;
        document.querySelectorAll('.view-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        
        const dailyEl = document.getElementById('dailyForecast');
        if (view === 'list') {
            dailyEl.style.gridTemplateColumns = '1fr';
        } else {
            dailyEl.style.gridTemplateColumns = 'repeat(auto-fit, minmax(140px, 1fr))';
        }
    }
});

// ============================================
// WEATHER ANIMATIONS
// ============================================
function createWeatherEffect(weatherMain, icon, isDaytime = true) {
    const existing = document.querySelector('.weather-effect');
    if (existing) existing.remove();
    const existingFlash = document.querySelector('.lightning-flash');
    if (existingFlash) existingFlash.remove();

    const container = document.createElement('div');
    container.className = 'weather-effect';
    document.body.appendChild(container);

    const type = weatherMain.toLowerCase();

    switch (type) {
        case 'rain':
        case 'drizzle':
            createRain(container, type === 'drizzle' ? 60 : 120);
            createClouds(container, 4, isDaytime);
            break;
        case 'snow':
            createSnow(container, 80);
            createClouds(container, 3, isDaytime);
            break;
        case 'thunderstorm':
            createThunderClouds(container, 5);
            createThunderRain(container, 180);
            createLightningBolts(container, 3);
            createScreenFlash();
            break;
        case 'clouds':
            createClouds(container, 6, isDaytime);
            if (isDaytime) createSun(container, true);
            else { createMoon(container); createStars(container, 30); }
            break;
        case 'clear':
            if (isDaytime) createSun(container);
            else { createMoon(container); createStars(container, 60); }
            break;
        case 'mist':
        case 'fog':
        case 'haze':
        case 'smoke':
            createMist(container);
            createClouds(container, 4, isDaytime);
            break;
        default:
            if (isDaytime) createSun(container);
            else { createMoon(container); createStars(container, 50); }
            break;
    }
}

function createRain(container, count) {
    for (let i = 0; i < count; i++) {
        const drop = document.createElement('div');
        drop.className = 'rain-drop';
        drop.style.left = Math.random() * 100 + '%';
        drop.style.animationDuration = (0.5 + Math.random() * 0.8) + 's';
        drop.style.animationDelay = Math.random() * 2 + 's';
        drop.style.opacity = 0.4 + Math.random() * 0.5;
        container.appendChild(drop);
    }
}

function createSnow(container, count) {
    const symbols = ['❄', '❅', '❆', '•'];
    for (let i = 0; i < count; i++) {
        const flake = document.createElement('div');
        flake.className = 'snowflake';
        flake.textContent = symbols[Math.floor(Math.random() * symbols.length)];
        flake.style.left = Math.random() * 100 + '%';
        flake.style.fontSize = (0.8 + Math.random() * 1.5) + 'em';
        flake.style.animationDuration = (5 + Math.random() * 10) + 's';
        flake.style.animationDelay = Math.random() * 5 + 's';
        container.appendChild(flake);
    }
}

function createClouds(container, count, isDaytime = true) {
    for (let i = 0; i < count; i++) {
        const cloud = document.createElement('div');
        cloud.className = 'cloud';
        const size = 120 + Math.random() * 200;
        cloud.style.width = size + 'px';
        cloud.style.height = size * 0.4 + 'px';
        cloud.style.top = (Math.random() * 40) + '%';
        cloud.style.animationDuration = (40 + Math.random() * 40) + 's';
        cloud.style.animationDelay = -Math.random() * 40 + 's';
        cloud.style.opacity = isDaytime
            ? (0.5 + Math.random() * 0.4)
            : (0.3 + Math.random() * 0.3);
        if (!isDaytime) {
            cloud.style.background = 'rgba(100, 100, 130, 0.5)';
        }
        container.appendChild(cloud);
    }
}

function createThunderClouds(container, count) {
    for (let i = 0; i < count; i++) {
        const cloud = document.createElement('div');
        cloud.className = 'thunder-cloud';
        const size = 180 + Math.random() * 250;
        cloud.style.width = size + 'px';
        cloud.style.height = size * 0.4 + 'px';
        cloud.style.top = (Math.random() * 35) + '%';
        cloud.style.animationDuration = (50 + Math.random() * 40) + 's';
        cloud.style.animationDelay = -Math.random() * 30 + 's';
        container.appendChild(cloud);
    }
}

function createThunderRain(container, count) {
    for (let i = 0; i < count; i++) {
        const drop = document.createElement('div');
        drop.className = 'thunder-rain';
        drop.style.left = Math.random() * 100 + '%';
        drop.style.animationDuration = (0.3 + Math.random() * 0.5) + 's';
        drop.style.animationDelay = Math.random() * 2 + 's';
        container.appendChild(drop);
    }
}

function createLightningBolts(container, count) {
    for (let i = 0; i < count; i++) {
        const bolt = document.createElement('div');
        bolt.className = 'lightning-bolt';
        bolt.style.left = (10 + Math.random() * 80) + '%';
        bolt.style.animationDelay = (i * 1.7) + 's';
        bolt.style.animationDuration = (4 + Math.random() * 2) + 's';
        container.appendChild(bolt);
    }
}

function createScreenFlash() {
    const flash = document.createElement('div');
    flash.className = 'lightning-flash';
    document.body.appendChild(flash);
}

function createSun(container, dimmed = false) {
    const sun = document.createElement('div');
    sun.className = 'sun';
    if (dimmed) sun.style.opacity = '0.4';
    container.appendChild(sun);
}

function createMoon(container) {
    const moon = document.createElement('div');
    moon.className = 'moon';
    container.appendChild(moon);
}

function createStars(container, count) {
    for (let i = 0; i < count; i++) {
        const star = document.createElement('div');
        star.className = 'star';
        star.style.top = Math.random() * 60 + '%';
        star.style.left = Math.random() * 100 + '%';
        star.style.animationDelay = Math.random() * 2 + 's';
        container.appendChild(star);
    }
}

function createMist(container) {
    const mist = document.createElement('div');
    mist.className = 'mist-layer';
    document.body.appendChild(mist);
}