#  Weather App (Python + Tkinter)

A simple desktop weather app. Search any city and see current conditions
plus a 5-day forecast. No API key needed — it uses the free
[Open-Meteo](https://open-meteo.com/) API.

## Features
- Search weather by city name (geocoded automatically)
- Current temperature, "feels like", humidity, wind speed
- Weather condition with emoji icon
- 5-day forecast strip
- Remembers the last city you searched
- Runs network calls in a background thread, so the window never freezes
- Friendly error messages (bad city name, no internet, server errors)

## Requirements
- Python 3.8+
- `tkinter` (ships with Python on Windows/Mac; on Linux you may need:
  `sudo apt install python3-tk`)
- Internet connection (no API key/signup required)

## Run it
```bash
python weather_app.py
```

## Project structure
```
weather_app/
├── weather_app.py   # the whole app (GUI + networking)
├── settings.json    # auto-created; stores your last searched city
└── README.md
```

## How it works
1. You type a city name and press **Search** (or Enter).
2. The app calls Open-Meteo's **geocoding API** to turn the city name
   into latitude/longitude.
3. It calls the **forecast API** with those coordinates to get current
   conditions and a 5-day daily forecast.
4. Results are rendered into the Tkinter window.

## Ideas to extend it
- Add a unit toggle (°C / °F)
- Add hourly forecast view
- Add a search history dropdown
- Package it as a standalone `.exe`/`.app` with `pyinstaller`
- Add city autocomplete using the geocoding API's multiple results
