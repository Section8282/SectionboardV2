# PiDash - Agent Development Guide

## Project Overview

PiDash is a Flask-based dashboard application that displays calendar events and weather information. It consists of:
- **Backend**: Flask API server in `backend/app.py`
- **Frontend**: Single-page HTML application in `static/index.html` with embedded CSS/JavaScript

## Development Environment

### Virtual Environment
```bash
# Activate virtual environment
source .venv/bin/activate

# Install dependencies (if needed)
pip install -r requirements.txt  # or individual packages
```

### Core Dependencies
- **Flask 3.1.2** - Web framework
- **icalendar 6.3.2** - iCal parsing
- **requests 2.32.5** - HTTP client
- **niquests 3.16.1** - Alternative HTTP client

## Running the Application

```bash
# Development server
source .venv/bin/activate
python backend/app.py
# Server runs on http://127.0.0.1:5055

# Production deployment
# Set PUBLIC_ICAL_URL environment variable first
export PUBLIC_ICAL_URL="your-calendar-url"
python backend/app.py
```

## Testing

### Current Testing Setup
- No project-specific test framework currently configured
- Flask's built-in testing utilities available via `flask.testing`
- No pytest installed (can be added if needed)

### Running Tests
```bash
# Currently no project tests exist
# To run icalendar library tests (for reference):
source .venv/bin/activate
python -m pytest .venv/lib/python*/site-packages/icalendar/tests/
```

### Adding Tests
If adding tests, install pytest first:
```bash
pip install pytest
# Then create test files in backend/test_*.py pattern
```

## Code Style Guidelines

### Python Code Style
- **Python Version**: 3.12.3
- **Indentation**: 4 spaces (no tabs)
- **Line Length**: Under 100 characters when reasonable
- **Import Style**: 
  - Standard library imports first
  - Third-party imports second
  - Local imports third
  - Each import on separate line or grouped with parentheses

#### Import Examples
```python
# Good
from datetime import datetime, timedelta, date
import os
import requests
from icalendar import Calendar

# Avoid
import datetime, os, requests
```

### Naming Conventions
- **Functions**: `snake_case` (e.g., `parse_events_from_calendar`)
- **Variables**: `snake_case` (e.g., `user_cal`, `merged_events`)
- **Constants**: `UPPER_SNAKE_CASE` (e.g., `PUBLIC_ICAL_URL`)
- **Classes**: `PascalCase` (if any are added)

### Error Handling
- Use specific exception handling where possible
- Include error messages in API responses for debugging
- Graceful degradation for non-critical features (like holidays feed)

#### Error Handling Examples
```python
# Good - Specific exception with context
try:
    user_cal = fetch_ical(PUBLIC_ICAL_URL)
    merged.extend(parse_events_from_calendar(user_cal, "icloud"))
except Exception as e:
    return jsonify({"error": f"Failed to fetch iCloud calendar: {e}"}), 500

# Good - Graceful fallback for non-critical features
try:
    hol_cal = fetch_ical(US_HOLIDAYS_ICAL_URL)
    merged.extend(parse_events_from_calendar(hol_cal, "holiday"))
except Exception:
    # If holidays fail, still return iCloud events
    pass
```

### Function Documentation
- Keep functions small and focused
- Use descriptive names that indicate purpose
- Complex logic should have brief comments explaining the "why"

### API Response Format
- Use consistent JSON responses
- Error responses should include descriptive error messages
- Success responses should follow expected data structure

#### API Response Examples
```python
# Error response
return jsonify({"error": "PUBLIC_ICAL_URL not set"}), 400

# Success response
return jsonify(merged_events)
```

## JavaScript/CSS Style Guidelines (Frontend)

### JavaScript Conventions
- **Functions**: `camelCase` (e.g., `loadEvents`, `fmtTimeLower`)
- **Constants**: `UPPER_SNAKE_CASE` (e.g., `TZ`, `KADENA`)
- **Variables**: `camelCase` (e.g., `eventsWrap`, `dayKey`)
- Use modern ES6+ features (const/let, arrow functions, template literals)

### CSS Conventions
- **Classes**: `kebab-case` (e.g., `.weather-box`, `.event-time-line`)
- **ID selectors**: `camelCase` (e.g., `#time`, `#weatherMeta`)
- Keep styles modular and component-based
- Use CSS Grid and Flexbox for layouts

## Environment Variables

### Required for Production
- `PUBLIC_ICAL_URL`: URL to your public iCal calendar feed

### Development Notes
- Default development server runs on `127.0.0.1:5055`
- Static files served from `static/` directory
- Weather data fetched from Open-Meteo API (hardcoded coordinates)

## File Structure

```
pidash/
├── backend/
│   └── app.py                 # Main Flask application
├── static/
│   ├── index.html            # Frontend SPA
│   └── wallpaper.jpg         # Background image
├── .venv/                    # Virtual environment
└── AGENTS.md                 # This file
```

## Common Development Tasks

### Adding New API Endpoints
1. Add route in `backend/app.py` using `@app.get("/api/...")` or appropriate method
2. Follow existing error handling patterns
3. Return consistent JSON responses

### Modifying Frontend
1. Edit `static/index.html`
2. JavaScript is embedded in `<script>` tags at bottom
3. CSS is embedded in `<style>` tags in head
4. Follow existing naming conventions and modular structure

### Adding Dependencies
1. Activate virtual environment: `source .venv/bin/activate`
2. Install package: `pip install package-name`
3. Update this documentation if relevant

## Security Considerations

- No authentication currently implemented
- Calendar URL should be public (no private credentials)
- Input validation should be added for any user inputs
- Consider rate limiting for API calls if deployed publicly

## Performance Notes

- Calendar data fetched and cached client-side every 5 minutes
- Weather data updated every 10 minutes
- Consider server-side caching for production deployments
- iCal parsing can be expensive for large calendars