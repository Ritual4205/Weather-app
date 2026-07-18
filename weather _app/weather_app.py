"""
Weather App
-----------
A simple desktop GUI weather application built with Tkinter.

Uses the free Open-Meteo API (https://open-meteo.com/) which requires
NO API key and NO signup — so this app works right out of the box.

Features:
- Search weather by city name
- Shows current temperature, "feels like", humidity, wind speed
- Shows a simple weather condition description + emoji icon
- Shows a 5-day forecast
- Remembers your last searched city between sessions
- Basic error handling (bad city name, no internet, etc.)

Run with:
    python weather_app.py
"""

import json
import os
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.request import urlopen
from urllib.parse import quote
from urllib.error import URLError, HTTPError

# ---------------------------------------------------------------------------
# Config / constants
# ---------------------------------------------------------------------------

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search?name={query}&count=5&language=en&format=json"
FORECAST_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude={lat}&longitude={lon}"
    "&current=temperature_2m,relative_humidity_2m,apparent_temperature,"
    "wind_speed_10m,weather_code"
    "&daily=weather_code,temperature_2m_max,temperature_2m_min"
    "&timezone=auto"
)

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

# WMO weather interpretation codes -> (description, emoji)
WEATHER_CODES = {
    0: ("Clear sky", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Depositing rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Moderate drizzle", "🌦️"),
    55: ("Dense drizzle", "🌧️"),
    56: ("Light freezing drizzle", "🌧️"),
    57: ("Dense freezing drizzle", "🌧️"),
    61: ("Slight rain", "🌦️"),
    63: ("Moderate rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    66: ("Light freezing rain", "🌧️"),
    67: ("Heavy freezing rain", "🌧️"),
    71: ("Slight snow fall", "🌨️"),
    73: ("Moderate snow fall", "🌨️"),
    75: ("Heavy snow fall", "❄️"),
    77: ("Snow grains", "❄️"),
    80: ("Slight rain showers", "🌦️"),
    81: ("Moderate rain showers", "🌧️"),
    82: ("Violent rain showers", "⛈️"),
    85: ("Slight snow showers", "🌨️"),
    86: ("Heavy snow showers", "❄️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm, slight hail", "⛈️"),
    99: ("Thunderstorm, heavy hail", "⛈️"),
}

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# ---------------------------------------------------------------------------
# Networking helpers (kept separate from GUI code)
# ---------------------------------------------------------------------------


def fetch_json(url, timeout=8):
    """Fetch a URL and parse the response as JSON."""
    with urlopen(url, timeout=timeout) as response:
        data = response.read().decode("utf-8")
    return json.loads(data)


def geocode_city(city_name):
    """
    Turn a city name into a list of location results.
    Returns a list of dicts like:
        {"name": "London", "country": "United Kingdom",
         "admin1": "England", "latitude": 51.5, "longitude": -0.12}
    """
    url = GEOCODE_URL.format(query=quote(city_name))
    result = fetch_json(url)
    return result.get("results", [])


def get_forecast(lat, lon):
    """Fetch current weather + daily forecast for a lat/lon pair."""
    url = FORECAST_URL.format(lat=lat, lon=lon)
    return fetch_json(url)


def describe_weather(code):
    return WEATHER_CODES.get(code, ("Unknown", "❓"))


# ---------------------------------------------------------------------------
# Settings persistence (remember last city)
# ---------------------------------------------------------------------------


def load_last_city():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("last_city", "")
    except (FileNotFoundError, json.JSONDecodeError):
        return ""


def save_last_city(city_name):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"last_city": city_name}, f)
    except OSError:
        pass  # non-critical, just skip saving


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------


class WeatherApp(tk.Tk):
    # Color palette
    BG = "#eef3f9"
    CARD_BG = "#ffffff"
    ACCENT = "#3b7dd8"
    TEXT_DARK = "#1f2933"
    TEXT_MUTED = "#6b7280"

    def __init__(self):
        super().__init__()
        self.title("Weather App")
        self.geometry("420x620")
        self.minsize(380, 560)
        self.configure(bg=self.BG)

        self._build_style()
        self._build_widgets()

        last_city = load_last_city()
        if last_city:
            self.city_entry.insert(0, last_city)
            self.after(300, self.search_weather)

    # ---- styling -----------------------------------------------------

    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TFrame", background=self.BG)
        style.configure("Card.TFrame", background=self.CARD_BG)
        style.configure(
            "TButton",
            background=self.ACCENT,
            foreground="white",
            font=("Segoe UI", 10, "bold"),
            padding=8,
            borderwidth=0,
        )
        style.map("TButton", background=[("active", "#2f66b3")])

    # ---- widget construction ------------------------------------------

    def _build_widgets(self):
        # --- Search bar ---
        search_frame = ttk.Frame(self, style="TFrame", padding=(16, 16, 16, 8))
        search_frame.pack(fill="x")

        self.city_entry = ttk.Entry(search_frame, font=("Segoe UI", 12))
        self.city_entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.city_entry.bind("<Return>", lambda event: self.search_weather())
        self.city_entry.focus_set()

        search_btn = ttk.Button(search_frame, text="Search", command=self.search_weather)
        search_btn.pack(side="left", padx=(8, 0))

        # --- Status label (loading / errors) ---
        self.status_var = tk.StringVar(value="Enter a city and press Search")
        self.status_label = tk.Label(
            self, textvariable=self.status_var, bg=self.BG, fg=self.TEXT_MUTED,
            font=("Segoe UI", 9), wraplength=380, justify="center"
        )
        self.status_label.pack(fill="x", padx=16)

        # --- Current weather card ---
        self.card = tk.Frame(self, bg=self.CARD_BG, bd=0, highlightthickness=0)
        self.card.pack(fill="x", padx=16, pady=12)

        self.location_var = tk.StringVar(value="")
        tk.Label(
            self.card, textvariable=self.location_var, bg=self.CARD_BG,
            fg=self.TEXT_DARK, font=("Segoe UI", 14, "bold")
        ).pack(pady=(16, 0))

        self.icon_var = tk.StringVar(value="")
        tk.Label(
            self.card, textvariable=self.icon_var, bg=self.CARD_BG, font=("Segoe UI", 48)
        ).pack(pady=(4, 0))

        self.temp_var = tk.StringVar(value="")
        tk.Label(
            self.card, textvariable=self.temp_var, bg=self.CARD_BG,
            fg=self.ACCENT, font=("Segoe UI", 32, "bold")
        ).pack()

        self.condition_var = tk.StringVar(value="")
        tk.Label(
            self.card, textvariable=self.condition_var, bg=self.CARD_BG,
            fg=self.TEXT_MUTED, font=("Segoe UI", 11)
        ).pack(pady=(0, 12))

        details = tk.Frame(self.card, bg=self.CARD_BG)
        details.pack(pady=(0, 16))

        self.feels_var = tk.StringVar(value="")
        self.humidity_var = tk.StringVar(value="")
        self.wind_var = tk.StringVar(value="")

        for var in (self.feels_var, self.humidity_var, self.wind_var):
            tk.Label(
                details, textvariable=var, bg=self.CARD_BG,
                fg=self.TEXT_DARK, font=("Segoe UI", 10)
            ).pack()

        # --- Forecast section ---
        tk.Label(
            self, text="5-Day Forecast", bg=self.BG, fg=self.TEXT_DARK,
            font=("Segoe UI", 11, "bold")
        ).pack(anchor="w", padx=16, pady=(4, 4))

        self.forecast_frame = tk.Frame(self, bg=self.BG)
        self.forecast_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    # ---- actions --------------------------------------------------------

    def search_weather(self):
        city = self.city_entry.get().strip()
        if not city:
            self.status_var.set("Please type a city name first.")
            return

        self.status_var.set(f"Looking up '{city}'...")
        self.update_idletasks()

        # Run network calls in a background thread so the GUI never freezes
        thread = threading.Thread(target=self._fetch_and_display, args=(city,), daemon=True)
        thread.start()

    def _fetch_and_display(self, city):
        try:
            locations = geocode_city(city)
            if not locations:
                self._set_status_threadsafe(f"No results found for '{city}'. Try another spelling.")
                return

            loc = locations[0]
            data = get_forecast(loc["latitude"], loc["longitude"])
            self.after(0, lambda: self._render(loc, data, city))
        except HTTPError as e:
            self._set_status_threadsafe(f"Server error ({e.code}). Please try again.")
        except URLError:
            self._set_status_threadsafe("No internet connection. Check your network and retry.")
        except (KeyError, ValueError, json.JSONDecodeError):
            self._set_status_threadsafe("Unexpected response from weather service.")
        except Exception as e:  # last-resort safety net
            self._set_status_threadsafe(f"Something went wrong: {e}")

    def _set_status_threadsafe(self, message):
        self.after(0, lambda: self.status_var.set(message))

    def _render(self, loc, data, original_query):
        current = data.get("current", {})
        daily = data.get("daily", {})

        # Location label
        parts = [loc.get("name", "")]
        if loc.get("admin1"):
            parts.append(loc["admin1"])
        if loc.get("country"):
            parts.append(loc["country"])
        self.location_var.set(", ".join(parts))

        # Current conditions
        code = current.get("weather_code")
        desc, emoji = describe_weather(code)
        self.icon_var.set(emoji)
        temp = current.get("temperature_2m")
        self.temp_var.set(f"{round(temp)}°C" if temp is not None else "--°C")
        self.condition_var.set(desc)

        feels = current.get("apparent_temperature")
        humidity = current.get("relative_humidity_2m")
        wind = current.get("wind_speed_10m")
        self.feels_var.set(f"Feels like: {round(feels)}°C" if feels is not None else "")
        self.humidity_var.set(f"Humidity: {humidity}%" if humidity is not None else "")
        self.wind_var.set(f"Wind: {wind} km/h" if wind is not None else "")

        # Forecast row
        for widget in self.forecast_frame.winfo_children():
            widget.destroy()

        dates = daily.get("time", [])
        codes = daily.get("weather_code", [])
        highs = daily.get("temperature_2m_max", [])
        lows = daily.get("temperature_2m_min", [])

        for i in range(min(5, len(dates))):
            day_label = self._weekday_label(dates[i], i)
            d_desc, d_emoji = describe_weather(codes[i] if i < len(codes) else None)
            high = round(highs[i]) if i < len(highs) else "--"
            low = round(lows[i]) if i < len(lows) else "--"

            col = tk.Frame(self.forecast_frame, bg=self.CARD_BG)
            col.pack(side="left", expand=True, fill="both", padx=4)

            tk.Label(col, text=day_label, bg=self.CARD_BG, fg=self.TEXT_DARK,
                     font=("Segoe UI", 9, "bold")).pack(pady=(8, 2))
            tk.Label(col, text=d_emoji, bg=self.CARD_BG, font=("Segoe UI", 18)).pack()
            tk.Label(col, text=f"{high}°", bg=self.CARD_BG, fg=self.ACCENT,
                     font=("Segoe UI", 10, "bold")).pack()
            tk.Label(col, text=f"{low}°", bg=self.CARD_BG, fg=self.TEXT_MUTED,
                     font=("Segoe UI", 9)).pack(pady=(0, 8))

        self.status_var.set("")
        save_last_city(original_query)

    @staticmethod
    def _weekday_label(iso_date, index):
        if index == 0:
            return "Today"
        try:
            import datetime
            dt = datetime.date.fromisoformat(iso_date)
            return DAY_NAMES[dt.weekday()]
        except (ValueError, ImportError):
            return iso_date[-2:]


if __name__ == "__main__":
    app = WeatherApp()
    app.mainloop()
