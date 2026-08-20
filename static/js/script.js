// ============================================
// REAL-TIME CLOCK + CITY TIME BACKGROUND
// ============================================
let clockInterval = null;
let cityTimeZone = null;
let cityTimezoneOffsetSeconds = 0;
let citySunrise = null;
let citySunset = null;

function startRealTimeClock(timeZone = null, offsetSeconds = 0) {
    if (clockInterval) clearInterval(clockInterval);

    cityTimeZone = null;
    cityTimezoneOffsetSeconds = Number(offsetSeconds || 0);

    // If Open-Meteo gives us a proper timezone such as Europe/London,
    // use it. OpenWeather fallback may leave timezone blank, so in that
    // case we use timezone_offset_seconds instead.
    if (timeZone && String(timeZone).trim()) {
        const candidate = String(timeZone).trim();

        try {
            new Intl.DateTimeFormat('en-US', {
                timeZone: candidate
            }).format(new Date());

            cityTimeZone = candidate;
        } catch (error) {
            console.warn(
                'Invalid timezone:',
                candidate,
                'Using UTC offset instead.'
            );
            cityTimeZone = null;
        }
    }

    console.log(
        '🕐 Clock started:',
        cityTimeZone || `UTC offset ${cityTimezoneOffsetSeconds}`
    );

    updateClock();
    clockInterval = setInterval(updateClock, 1000);
}

function getCityDateParts() {
    try {
        // Use real IANA timezone when available
        if (cityTimeZone) {
            const parts = new Intl.DateTimeFormat('en-US', {
                timeZone: cityTimeZone,
                weekday: 'long',
                month: 'long',
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit',
                hour12: false
            }).formatToParts(new Date());

            const values = {};

            parts.forEach(part => {
                if (part.type !== 'literal') {
                    values[part.type] = part.value;
                }
            });

            let hour = Number(values.hour);

            // Some browsers can return 24 for midnight
            if (hour === 24) hour = 0;

            return {
                dayName: values.weekday || '',
                monthName: values.month || '',
                date: values.day || '',
                hour,
                minute: Number(values.minute || 0),
                second: Number(values.second || 0)
            };
        }

        // OpenWeather fallback:
        // Calculate city time using timezone_offset_seconds
        const cityNow = new Date(
            Date.now() + cityTimezoneOffsetSeconds * 1000
        );

        const parts = new Intl.DateTimeFormat('en-US', {
            timeZone: 'UTC',
            weekday: 'long',
            month: 'long',
            day: 'numeric'
        }).formatToParts(cityNow);

        const values = {};

        parts.forEach(part => {
            if (part.type !== 'literal') {
                values[part.type] = part.value;
            }
        });

        return {
            dayName: values.weekday || '',
            monthName: values.month || '',
            date: values.day || '',
            hour: cityNow.getUTCHours(),
            minute: cityNow.getUTCMinutes(),
            second: cityNow.getUTCSeconds()
        };

    } catch (error) {
        console.error('❌ City clock error:', error);

        const cityNow = new Date(
            Date.now() + cityTimezoneOffsetSeconds * 1000
        );

        return {
            dayName: cityNow.toLocaleDateString('en-US', {
                weekday: 'long',
                timeZone: 'UTC'
            }),
            monthName: cityNow.toLocaleDateString('en-US', {
                month: 'long',
                timeZone: 'UTC'
            }),
            date: cityNow.getUTCDate(),
            hour: cityNow.getUTCHours(),
            minute: cityNow.getUTCMinutes(),
            second: cityNow.getUTCSeconds()
        };
    }
}

function updateClock() {
    const cityDate = getCityDateParts();
    const hours24 = cityDate.hour;
    const minutes = String(cityDate.minute).padStart(2, '0');
    const seconds = String(cityDate.second).padStart(2, '0');
    const period = hours24 >= 12 ? 'PM' : 'AM';
    const hours12 = hours24 % 12 || 12;
    const hoursDisplay = String(hours12).padStart(2, '0');

    const dateTimeEl = document.getElementById('dateTime');

    if (dateTimeEl) {
        dateTimeEl.innerHTML = `
            <span class="date-text">${cityDate.dayName}, ${cityDate.monthName} ${cityDate.date}</span>
            <span class="time-text">
                ${hoursDisplay}:${minutes}<span class="seconds">:${seconds}</span>
                <span class="ampm">${period}</span>
            </span>
        `;
    }

    updateTimeBackground(hours24, cityDate.minute);
}

function updateTimeBackground(hour, minute = 0) {
    let newPeriod;

    if (citySunrise === null || citySunset === null) {
        if (hour >= 5 && hour < 12) newPeriod = 'morning';
        else if (hour >= 12 && hour < 17) newPeriod = 'afternoon';
        else if (hour >= 17 && hour < 20) newPeriod = 'sunset';
        else newPeriod = 'night';
    } else {
        const currentMinutes = hour * 60 + minute;
        const dawnStart = citySunrise - 30;
        const morningEnd = citySunrise + 240;
        const sunsetStart = citySunset - 60;
        const nightStart = citySunset + 30;

        if (currentMinutes < dawnStart || currentMinutes >= nightStart) {
            newPeriod = 'night';
        } else if (currentMinutes < morningEnd) {
            newPeriod = 'morning';
        } else if (currentMinutes < sunsetStart) {
            newPeriod = 'afternoon';
        } else {
            newPeriod = 'sunset';
        }
    }

    document.body.classList.remove(
        'time-morning',
        'time-afternoon',
        'time-sunset',
        'time-night',
        'time-dawn',
        'time-day',
        'time-dusk'
    );

    document.body.classList.add(`time-${newPeriod}`);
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
    if (!navigator.geolocation) {
        return alert('Geolocation not supported');
    }

    loader.classList.remove('hidden');

    navigator.geolocation.getCurrentPosition(
        pos => fetchWeather({
            lat: pos.coords.latitude,
            lon: pos.coords.longitude
        }),
        () => {
            loader.classList.add('hidden');
            alert('Location access denied');
        }
    );
});

unitBtns.forEach(btn => btn.addEventListener('click', () => {
    unitBtns.forEach(b => b.classList.remove('active'));

    btn.classList.add('active');
    currentUnit = btn.dataset.unit;

    if (currentCity) {
        fetchWeather({ city: currentCity });
    }
}));

document.querySelectorAll('.quick-city').forEach(link => {
    link.addEventListener('click', e => {
        e.preventDefault();

        fetchWeather({
            city: link.dataset.city
        });
    });
});

const urlParams = new URLSearchParams(window.location.search);

if (urlParams.get('city')) {
    fetchWeather({
        city: urlParams.get('city')
    });
} else {
    fetchWeather({
        city: 'London'
    });
}


// ============================================
// FETCH WEATHER
// ============================================

async function fetchWeather({ city, lat, lon }) {
    loader.classList.remove('hidden');
    weatherContent.classList.add('hidden');

    hideError();

    const params = new URLSearchParams({
        units: currentUnit
    });

    if (city) {
        params.append('city', city);
    }

    if (
        lat !== undefined &&
        lat !== null &&
        lon !== undefined &&
        lon !== null
    ) {
        params.append('lat', lat);
        params.append('lon', lon);
    }

    try {
        const res = await fetch(`/api/weather/?${params}`);
        const json = await res.json();

        console.log('📥 API Response:', json);

        if (json.success) {
            renderWeather(json.data);
        } else {
            showError(
                json.error || 'City not found!'
            );
        }

    } catch (err) {
        console.error('❌ Fetch error:', err);

        showError(
            'Network error. Please check your internet connection.'
        );

    } finally {
        loader.classList.add('hidden');
    }
}


// ============================================
// ERRORS
// ============================================

function showError(msg) {
    let errorEl = document.getElementById('errorMsg');

    if (!errorEl) {
        errorEl = document.createElement('div');
        errorEl.id = 'errorMsg';
        errorEl.className = 'error-banner';

        document.querySelector('.container').insertBefore(
            errorEl,
            document.getElementById('loader')
        );
    }

    errorEl.innerHTML = `
        <i class="fa-solid fa-triangle-exclamation"></i> ${msg}
    `;

    errorEl.classList.remove('hidden');

    setTimeout(
        () => hideError(),
        5000
    );
}

function hideError() {
    const errorEl = document.getElementById('errorMsg');

    if (errorEl) {
        errorEl.classList.add('hidden');
    }
}


// ============================================
// RENDER WEATHER
// ============================================

function renderWeather(d) {
    try {
        console.log('🎨 Rendering weather for:', d.city);
        console.log('🌍 Timezone:', d.timezone);
        console.log(
            '⏱ UTC Offset:',
            d.timezone_offset_seconds
        );

        currentCity = d.city;
        currentCountry = d.country;

        const unitSymbol =
            d.units === 'metric' ? '°C' : '°F';

        const speedUnit =
            d.units === 'metric' ? 'm/s' : 'mph';


        const cityEl =
            document.getElementById('cityName');

        if (cityEl) {
            cityEl.textContent =
                `${d.city}${d.country ? ', ' + d.country : ''}`;
        }


        // ========================================
        // SUNRISE / SUNSET
        // ========================================

        citySunrise = null;
        citySunset = null;

        if (d.sunrise && d.sunset) {
            const [srH, srM] =
                d.sunrise.split(':').map(Number);

            const [ssH, ssM] =
                d.sunset.split(':').map(Number);

            if (
                Number.isFinite(srH) &&
                Number.isFinite(srM)
            ) {
                citySunrise =
                    srH * 60 + srM;
            }

            if (
                Number.isFinite(ssH) &&
                Number.isFinite(ssM)
            ) {
                citySunset =
                    ssH * 60 + ssM;
            }
        }


        // ========================================
        // CITY CLOCK FIX
        // ========================================

        startRealTimeClock(
            d.timezone || null,
            d.timezone_offset_seconds || 0
        );


        // ========================================
        // CURRENT WEATHER
        // ========================================

        const iconEl =
            document.getElementById('weatherIcon');

        if (iconEl) {
            iconEl.src =
                `https://openweathermap.org/img/wn/${d.icon}@4x.png`;
        }


        const tempEl =
            document.getElementById('temperature');

        if (tempEl) {
            tempEl.textContent =
                `${d.temp}${unitSymbol}`;
        }


        const descEl =
            document.getElementById('description');

        if (descEl) {
            descEl.textContent =
                d.description;
        }


        const feelsEl =
            document.getElementById('feelsLike');

        if (feelsEl) {
            feelsEl.textContent =
                `Feels like ${d.feels_like}${unitSymbol}`;
        }


        setText(
            'humidity',
            `${d.humidity}%`
        );

        setText(
            'wind',
            `${d.wind_speed} ${speedUnit} ${d.wind_direction || ''}`
        );

        setText(
            'pressure',
            `${d.pressure} hPa`
        );

        setText(
            'visibility',
            `${d.visibility} km`
        );

        setText(
            'sunrise',
            d.sunrise
        );

        setText(
            'sunset',
            d.sunset
        );


        // ========================================
        // AIR QUALITY
        // ========================================

        const aqiEl =
            document.getElementById('aqi');

        if (aqiEl) {
            aqiEl.textContent =
                d.aqi_label;

            aqiEl.style.color =
                d.aqi_color;
        }


        // ========================================
        // MAX / MIN
        // ========================================

        const maxminEl =
            document.getElementById('maxmin');

        if (maxminEl) {
            maxminEl.innerHTML =
                `<span style="color:#ff6b6b;">↑ ${d.temp_max}${unitSymbol}</span> / ` +
                `<span style="color:#4dabf7;">↓ ${d.temp_min}${unitSymbol}</span>`;
        }


        // ========================================
        // HOURLY FORECAST
        // ========================================

        const hourlyEl =
            document.getElementById('hourlyForecast');

        if (
            hourlyEl &&
            d.hourly &&
            d.hourly.length > 0
        ) {
            hourlyEl.innerHTML =
                d.hourly.map(h => `
                    <div class="hourly-item">

                        <p class="hour-time">
                            ${h.time}
                        </p>

                        <img
                            src="https://openweathermap.org/img/wn/${h.icon}@2x.png"
                            alt="weather"
                        >

                        <strong>
                            ${h.temp}${unitSymbol}
                        </strong>

                        ${
                            h.pop > 0
                                ? `
                                    <p class="pop">
                                        <i class="fa-solid fa-droplet"></i>
                                        ${h.pop}%
                                    </p>
                                `
                                : ''
                        }

                    </div>
                `).join('');
        }


        // ========================================
        // DAILY FORECAST
        // ========================================

        const dailyEl =
            document.getElementById('dailyForecast');

        if (
            dailyEl &&
            d.daily &&
            d.daily.length > 0
        ) {
            dailyEl.innerHTML =
                d.daily.map(day => `
                    <div class="daily-item ${day.is_today ? 'today' : ''} ${day.is_forecast ? 'extended' : ''}">

                        ${
                            day.is_forecast
                                ? '<span class="extended-badge">Extended</span>'
                                : ''
                        }

                        <p class="day">
                            ${day.is_today ? 'Today' : day.day_full}
                        </p>

                        <p
                            style="
                                font-size:0.7rem;
                                color:var(--text-secondary);
                            "
                        >
                            ${day.day_short}
                        </p>

                        <img
                            src="https://openweathermap.org/img/wn/${day.icon}@2x.png"
                            alt="weather"
                        >

                        <p class="desc">
                            ${day.description}
                        </p>

                        <div class="temps">

                            <span class="temp-max">
                                <i class="fa-solid fa-arrow-up"></i>
                                ${day.temp_max}${unitSymbol}
                            </span>

                            <span class="temp-min">
                                <i class="fa-solid fa-arrow-down"></i>
                                ${day.temp_min}${unitSymbol}
                            </span>

                        </div>

                        <div class="day-extra">

                            <span>
                                <i class="fa-solid fa-droplet"></i>
                                ${day.pop}%
                            </span>

                            <span>
                                <i class="fa-solid fa-wind"></i>
                                ${day.wind}
                            </span>

                        </div>

                        ${
                            day.uv
                                ? `
                                    <div
                                        style="
                                            margin-top:0.3rem;
                                            font-size:0.7rem;
                                        "
                                    >
                                        <i
                                            class="fa-solid fa-sun"
                                            style="color:#ffd700;"
                                        ></i>
                                        UV ${Math.round(day.uv)}
                                    </div>
                                `
                                : ''
                        }

                    </div>
                `).join('');
        }


        // ========================================
        // CHART
        // ========================================

        if (
            d.hourly &&
            d.hourly.length > 0
        ) {
            drawChart(
                d.hourly,
                unitSymbol
            );
        }


        // ========================================
        // WEATHER / TIME CLASSES
        // ========================================

        document.body.classList.remove(
            'weather-clear',
            'weather-clouds',
            'weather-rain',
            'weather-drizzle',
            'weather-snow',
            'weather-thunderstorm',
            'weather-mist',
            'weather-fog',
            'weather-haze',
            'weather-smoke',
            'time-morning',
            'time-afternoon',
            'time-sunset',
            'time-night',
            'time-dawn',
            'time-day',
            'time-dusk'
        );

        document.body.classList.add(
            `weather-${String(d.main || 'clear').toLowerCase()}`
        );

        // Recalculate using searched city's clock.
        updateClock();


        // ========================================
        // WEATHER EFFECTS
        // ========================================

        if (
            typeof createWeatherEffect ===
            'function'
        ) {
            createWeatherEffect(
                d.main,
                d.icon,
                d.is_daytime,
                {
                    is_raining:
                        d.is_raining,

                    is_snowing:
                        d.is_snowing,

                    rain_amount:
                        d.rain_amount,

                    snow_amount:
                        d.snow_amount
                }
            );
        }

        weatherContent.classList.remove(
            'hidden'
        );

        console.log(
            '✅ Weather rendered successfully'
        );

    } catch (err) {
        console.error(
            '❌ Render error:',
            err
        );

        showError(
            'Error displaying weather data. Check console for details.'
        );
    }
}


// ============================================
// SET TEXT
// ============================================

function setText(id, text) {
    const el =
        document.getElementById(id);

    if (el) {
        el.textContent =
            text;
    }
}


// ============================================
// TEMPERATURE CHART
// ============================================

function drawChart(hourly, unit) {
    const canvas =
        document.getElementById(
            'tempChart'
        );

    if (
        !canvas ||
        typeof Chart === 'undefined'
    ) {
        return;
    }

    const ctx =
        canvas.getContext('2d');

    if (tempChart) {
        tempChart.destroy();
    }

    const temps =
        hourly.map(h => h.temp);

    const feels =
        hourly.map(h => h.feels_like);

    const maxTemp =
        Math.max(...temps);

    const minTemp =
        Math.min(...temps);

    tempChart =
        new Chart(ctx, {
            type: 'line',

            data: {
                labels:
                    hourly.map(
                        h => h.time
                    ),

                datasets: [
                    {
                        label:
                            `Temperature (${unit})`,

                        data:
                            temps,

                        borderColor:
                            '#ffd700',

                        backgroundColor:
                            'rgba(255, 215, 0, 0.2)',

                        tension:
                            0.4,

                        fill:
                            true,

                        pointRadius:
                            6,

                        pointBackgroundColor:
                            '#ffd700',
                    },

                    {
                        label:
                            `Feels Like (${unit})`,

                        data:
                            feels,

                        borderColor:
                            '#ff6b6b',

                        borderDash:
                            [5, 5],

                        tension:
                            0.4,

                        fill:
                            false,

                        pointRadius:
                            4,
                    }
                ]
            },

            options: {
                responsive:
                    true,

                plugins: {
                    legend: {
                        labels: {
                            color:
                                '#fff'
                        }
                    }
                },

                scales: {
                    x: {
                        ticks: {
                            color:
                                '#fff'
                        },

                        grid: {
                            color:
                                'rgba(255,255,255,0.1)'
                        }
                    },

                    y: {
                        ticks: {
                            color:
                                '#fff'
                        },

                        grid: {
                            color:
                                'rgba(255,255,255,0.1)'
                        },

                        suggestedMin:
                            minTemp - 3,

                        suggestedMax:
                            maxTemp + 3,
                    }
                }
            }
        });
}


// ============================================
// FAVORITES
// ============================================

document.getElementById('favBtn')
    ?.addEventListener(
        'click',
        async () => {

            if (!currentCity) return;

            try {
                const csrfToken =
                    document.cookie
                        .split('; ')
                        .find(
                            row =>
                                row.startsWith(
                                    'csrftoken='
                                )
                        )
                        ?.split('=')[1] || '';

                const res =
                    await fetch(
                        '/favorites/add/',
                        {
                            method:
                                'POST',

                            headers: {
                                'Content-Type':
                                    'application/json',

                                'X-CSRFToken':
                                    csrfToken
                            },

                            body:
                                JSON.stringify({
                                    city:
                                        currentCity,

                                    country:
                                        currentCountry
                                })
                        }
                    );

                const data =
                    await res.json();

                if (data.success) {
                    alert(
                        data.created
                            ? 'Added to favorites!'
                            : 'Already in favorites'
                    );

                } else {
                    alert(
                        data.error ||
                        'Unable to add favorite.'
                    );
                }

            } catch (error) {
                console.error(
                    '❌ Favorite error:',
                    error
                );

                alert(
                    'Unable to add favorite right now.'
                );
            }
        }
    );


// ============================================
// GRID / LIST VIEW
// ============================================

document.addEventListener(
    'click',
    e => {

        if (
            e.target.closest(
                '.view-btn'
            )
        ) {
            const btn =
                e.target.closest(
                    '.view-btn'
                );

            const view =
                btn.dataset.view;

            document
                .querySelectorAll(
                    '.view-btn'
                )
                .forEach(
                    b => {
                        b.classList.remove(
                            'active'
                        );
                    }
                );

            btn.classList.add(
                'active'
            );

            const dailyEl =
                document.getElementById(
                    'dailyForecast'
                );

            if (!dailyEl) return;

            if (
                view === 'list'
            ) {
                dailyEl
                    .style
                    .gridTemplateColumns =
                    '1fr';

            } else {
                dailyEl
                    .style
                    .gridTemplateColumns =
                    'repeat(auto-fit, minmax(140px, 1fr))';
            }
        }
    }
);


// ============================================
// WEATHER ANIMATIONS
// ============================================

function createWeatherEffect(
    weatherMain,
    icon,
    isDaytime = true,
    extraData = {}
) {
    const existing =
        document.querySelector(
            '.weather-effect'
        );

    if (existing) {
        existing.remove();
    }

    const existingFlash =
        document.querySelector(
            '.lightning-flash'
        );

    if (existingFlash) {
        existingFlash.remove();
    }

    document
        .querySelectorAll(
            '.mist-layer'
        )
        .forEach(
            el => el.remove()
        );

    const container =
        document.createElement(
            'div'
        );

    container.className =
        'weather-effect';

    document.body.appendChild(
        container
    );

    let type =
        String(
            weatherMain || ''
        ).toLowerCase();

    // Only trust backend rain/snow flags.
    if (
        extraData.is_snowing === true
    ) {
        type = 'snow';

        console.log(
            '❄️ SNOW animation'
        );

    } else if (
        extraData.is_raining === true
    ) {
        type = 'rain';

        console.log(
            '🌧️ RAIN animation'
        );
    }

    console.log(
        '🎬 Animation type:',
        type
    );

    switch (type) {

        case 'rain': {
            const rainCount =
                (
                    extraData.rain_amount ||
                    0
                ) > 2
                    ? 200
                    : 120;

            createRain(
                container,
                rainCount
            );

            createClouds(
                container,
                5,
                isDaytime
            );

            break;
        }

        case 'drizzle':

            createRain(
                container,
                60
            );

            createClouds(
                container,
                4,
                isDaytime
            );

            break;


        case 'snow':

            createSnow(
                container,
                80
            );

            createClouds(
                container,
                3,
                isDaytime
            );

            break;


        case 'thunderstorm':

            createThunderClouds(
                container,
                5
            );

            createThunderRain(
                container,
                180
            );

            createLightningBolts(
                container,
                3
            );

            createScreenFlash();

            break;


        case 'clouds':

            createClouds(
                container,
                6,
                isDaytime
            );

            if (isDaytime) {
                createSun(
                    container,
                    true
                );

            } else {
                createMoon(
                    container
                );

                createStars(
                    container,
                    30
                );
            }

            break;


        case 'clear':

            if (isDaytime) {
                createSun(
                    container
                );

            } else {
                createMoon(
                    container
                );

                createStars(
                    container,
                    60
                );
            }

            break;


        case 'mist':
        case 'fog':
        case 'haze':
        case 'smoke':

            createMist(
                container
            );

            createClouds(
                container,
                4,
                isDaytime
            );

            break;


        default:

            if (isDaytime) {
                createSun(
                    container
                );

            } else {
                createMoon(
                    container
                );

                createStars(
                    container,
                    50
                );
            }

            break;
    }
}


// ============================================
// RAIN
// ============================================

function createRain(
    container,
    count
) {
    for (
        let i = 0;
        i < count;
        i++
    ) {
        const drop =
            document.createElement(
                'div'
            );

        drop.className =
            'rain-drop';

        drop.style.left =
            Math.random() *
            100 +
            '%';

        drop.style.animationDuration =
            (
                0.5 +
                Math.random() *
                0.8
            ) +
            's';

        drop.style.animationDelay =
            Math.random() *
            2 +
            's';

        drop.style.opacity =
            0.4 +
            Math.random() *
            0.5;

        container.appendChild(
            drop
        );
    }
}


// ============================================
// SNOW
// ============================================

function createSnow(
    container,
    count
) {
    const symbols = [
        '❄',
        '❅',
        '❆',
        '•'
    ];

    for (
        let i = 0;
        i < count;
        i++
    ) {
        const flake =
            document.createElement(
                'div'
            );

        flake.className =
            'snowflake';

        flake.textContent =
            symbols[
                Math.floor(
                    Math.random() *
                    symbols.length
                )
            ];

        flake.style.left =
            Math.random() *
            100 +
            '%';

        flake.style.fontSize =
            (
                0.8 +
                Math.random() *
                1.5
            ) +
            'em';

        flake.style.animationDuration =
            (
                5 +
                Math.random() *
                10
            ) +
            's';

        flake.style.animationDelay =
            Math.random() *
            5 +
            's';

        container.appendChild(
            flake
        );
    }
}


// ============================================
// CLOUDS
// ============================================

function createClouds(
    container,
    count,
    isDaytime = true
) {
    for (
        let i = 0;
        i < count;
        i++
    ) {
        const cloud =
            document.createElement(
                'div'
            );

        cloud.className =
            'cloud';

        const size =
            120 +
            Math.random() *
            200;

        cloud.style.width =
            size +
            'px';

        cloud.style.height =
            size *
            0.4 +
            'px';

        cloud.style.top =
            Math.random() *
            40 +
            '%';

        cloud.style.animationDuration =
            (
                40 +
                Math.random() *
                40
            ) +
            's';

        cloud.style.animationDelay =
            -Math.random() *
            40 +
            's';

        cloud.style.opacity =
            isDaytime
                ? (
                    0.5 +
                    Math.random() *
                    0.4
                )
                : (
                    0.3 +
                    Math.random() *
                    0.3
                );

        if (!isDaytime) {
            cloud.style.background =
                'rgba(100, 100, 130, 0.5)';
        }

        container.appendChild(
            cloud
        );
    }
}


// ============================================
// THUNDER CLOUDS
// ============================================

function createThunderClouds(
    container,
    count
) {
    for (
        let i = 0;
        i < count;
        i++
    ) {
        const cloud =
            document.createElement(
                'div'
            );

        cloud.className =
            'thunder-cloud';

        const size =
            180 +
            Math.random() *
            250;

        cloud.style.width =
            size +
            'px';

        cloud.style.height =
            size *
            0.4 +
            'px';

        cloud.style.top =
            Math.random() *
            35 +
            '%';

        cloud.style.animationDuration =
            (
                50 +
                Math.random() *
                40
            ) +
            's';

        cloud.style.animationDelay =
            -Math.random() *
            30 +
            's';

        container.appendChild(
            cloud
        );
    }
}


// ============================================
// THUNDER RAIN
// ============================================

function createThunderRain(
    container,
    count
) {
    for (
        let i = 0;
        i < count;
        i++
    ) {
        const drop =
            document.createElement(
                'div'
            );

        drop.className =
            'thunder-rain';

        drop.style.left =
            Math.random() *
            100 +
            '%';

        drop.style.animationDuration =
            (
                0.3 +
                Math.random() *
                0.5
            ) +
            's';

        drop.style.animationDelay =
            Math.random() *
            2 +
            's';

        container.appendChild(
            drop
        );
    }
}


// ============================================
// LIGHTNING
// ============================================

function createLightningBolts(
    container,
    count
) {
    for (
        let i = 0;
        i < count;
        i++
    ) {
        const bolt =
            document.createElement(
                'div'
            );

        bolt.className =
            'lightning-bolt';

        bolt.style.left =
            (
                10 +
                Math.random() *
                80
            ) +
            '%';

        bolt.style.animationDelay =
            (
                i *
                1.7
            ) +
            's';

        bolt.style.animationDuration =
            (
                4 +
                Math.random() *
                2
            ) +
            's';

        container.appendChild(
            bolt
        );
    }
}


function createScreenFlash() {
    const flash =
        document.createElement(
            'div'
        );

    flash.className =
        'lightning-flash';

    document.body.appendChild(
        flash
    );
}


// ============================================
// SUN
// ============================================

function createSun(
    container,
    dimmed = false
) {
    const sun =
        document.createElement(
            'div'
        );

    sun.className =
        'sun';

    if (dimmed) {
        sun.style.opacity =
            '0.4';
    }

    container.appendChild(
        sun
    );
}


// ============================================
// MOON
// ============================================

function createMoon(
    container
) {
    const moon =
        document.createElement(
            'div'
        );

    moon.className =
        'moon';

    container.appendChild(
        moon
    );
}


// ============================================
// STARS
// ============================================

function createStars(
    container,
    count
) {
    for (
        let i = 0;
        i < count;
        i++
    ) {
        const star =
            document.createElement(
                'div'
            );

        star.className =
            'star';

        star.style.top =
            Math.random() *
            60 +
            '%';

        star.style.left =
            Math.random() *
            100 +
            '%';

        star.style.animationDelay =
            Math.random() *
            2 +
            's';

        container.appendChild(
            star
        );
    }
}


// ============================================
// MIST
// ============================================

function createMist(
    container
) {
    const mist =
        document.createElement(
            'div'
        );

    mist.className =
        'mist-layer';

    document.body.appendChild(
        mist
    );
}
