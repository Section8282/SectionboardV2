# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PiDash is a Flask-based dashboard application that displays calendar events, weather information, and currency exchange rates. It's designed as a single-page application with a Python backend and embedded HTML/CSS/JavaScript frontend.

**Tech Stack:**
- Backend: Flask 3.1.2
- Frontend: Vanilla JavaScript (ES6+), embedded in HTML
- Calendar parsing: icalendar 6.3.2
- HTTP client: requests 2.31.0

## Development Commands

### Environment Setup
```bash
# Activate virtual environment (required for all commands)
source .venv/bin/activate

# Install dependencies (if needed)
pip install flask icalendar requests
```

### Running the Application
```bash
# Development server
source .venv/bin/activate
python backend/app.py
# Server runs on http://127.0.0.1:5055

# Production deployment (set environment variable first)
export PUBLIC_ICAL_URL="your-calendar-url"
python backend/app.py
```

### Testing
No test framework currently configured. Flask's built-in testing utilities are available via `flask.testing` if tests need to be added.

To add tests, first install pytest:
```bash
pip install pytest
# Then create test files in backend/test_*.py pattern
```

## Architecture

### Backend Structure (backend/app.py)

**Core Components:**
- Flask API server serving both static files and REST endpoints
- iCal feed parsing and aggregation (personal calendar + US holidays)
- In-memory config storage (todos, calendar URLs)
- Simple password-based admin authentication

**Key API Endpoints:**
- `GET /` - Serves index.html
- `GET /api/events` - Returns merged calendar events (personal + holidays)
- `GET /api/calendar` - Returns current calendar URLs
- `POST /api/calendar` - Updates calendar URLs (admin only)
- `GET /api/todos` - Returns todo list
- `POST /api/todos` - Adds todo (admin only)
- `PUT /api/todos` - Toggles todo completion (admin only)
- `DELETE /api/todos` - Deletes todo (admin only)

**Event Processing Pipeline:**
1. `fetch_ical(url)` - Downloads iCal feed
2. `parse_events_from_calendar(cal, source)` - Extracts VEVENT components
3. `filter_and_sort(events)` - Filters to 30 days past, 210 days future, sorts chronologically

**Admin Authentication:**
Protected endpoints use `@admin_required` decorator checking `Authorization` header for password "admin123" (hardcoded in app.py:92).

### Frontend Structure (static/index.html)

**Single-file SPA with embedded CSS and JavaScript:**
- CSS Grid layout with 2-column design (left: time/weather, right: calendar)
- Real-time updates via JavaScript intervals
- No framework dependencies

**Key JavaScript Constants:**
- `TZ = "Asia/Tokyo"` - Hardcoded timezone
- `KADENA = {lat:26.3556, lon:127.767}` - Hardcoded weather coordinates (Okinawa)

**Update Intervals:**
- Clock: 1 second
- Weather: 10 minutes (600,000ms)
- Calendar events: 5 minutes (300,000ms)
- Yen exchange rate: 5 minutes (300,000ms)

**Data Flow:**
1. `loadEvents()` - Fetches from `/api/events`, groups by day, renders to 6-week grid
2. `loadWeather()` - Fetches from Open-Meteo API, displays current + 3-day forecast
3. `loadYenRate()` - Fetches USD/JPY rate from exchangerate-api.com
4. `tick()` - Updates time/date display every second

**Event Rendering:**
- Events grouped by day, max 3 events displayed per day
- Holidays displayed first (sorted by source type)
- All-day events determined by date-only format or `allDay` flag
- Visual distinction for holidays (gold border)

## Code Conventions

### Python Style
- Python 3.12.3
- 4-space indentation
- `snake_case` for functions/variables
- `UPPER_SNAKE_CASE` for constants
- Import order: standard library, third-party, local

### JavaScript Style
- Modern ES6+ (const/let, arrow functions, template literals)
- `camelCase` for functions/variables
- `UPPER_SNAKE_CASE` for constants
- `Intl` API for date/time formatting (timezone-aware)

### CSS Style
- `kebab-case` for classes (`.weather-box`, `.event-time-line`)
- `camelCase` for IDs (`#time`, `#weatherMeta`)
- CSS Grid and Flexbox for layouts

## Important Implementation Notes

### Timezone Handling
All date/time operations use `Intl.DateTimeFormat` with `timeZone: "Asia/Tokyo"`. The timezone is hardcoded and affects:
- Clock display
- Calendar day grouping
- Event time formatting

To change timezone, update the `TZ` constant in index.html:342 and ensure all Intl formatters use it.

### Calendar Event Processing
- Events are filtered to range: -30 days to +210 days from current date
- All-day detection: `isinstance(dt, date) and not isinstance(dt, datetime)` or 10-character ISO string
- Event sources: "icloud" (personal), "holiday" (US federal holidays)
- Graceful degradation: if holidays feed fails, personal events still load

### In-Memory Storage Limitation
The `config` dict (app.py:98-102) stores todos and calendar URLs in memory. This means:
- Data lost on server restart
- Not suitable for multi-process deployments
- For production, migrate to persistent storage (database, Redis, etc.)

### Security Considerations
- Admin password is hardcoded ("admin123" in app.py:92)
- No HTTPS enforcement
- No CORS configuration
- Calendar URLs should be public (no OAuth/credentials)
- Input validation minimal

## Environment Variables

**Required for production:**
- `PUBLIC_ICAL_URL` - URL to public iCal calendar feed (supports iCloud, Google Calendar, etc.)

**Defaults:**
- Server host: `127.0.0.1`
- Server port: `5055`
- Holidays feed: Google Calendar US Federal Holidays (hardcoded)
