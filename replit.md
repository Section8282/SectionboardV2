# PiDash

A Flask-based dashboard application that displays calendar events, weather information, and currency exchange rates. Designed as a single-page application with a Python backend and embedded HTML/CSS/JavaScript frontend.

## Overview

- **Purpose**: Personal dashboard showing time, weather (for Okinawa/Kadena), calendar events, and USD/JPY exchange rate
- **Current State**: Fully functional, running on port 5000

## Tech Stack

- **Backend**: Flask 3.x (Python 3.11)
- **Frontend**: Vanilla JavaScript (ES6+), embedded in HTML
- **Calendar parsing**: icalendar
- **HTTP client**: requests

## Project Structure

```
backend/
  app.py          # Flask API server
static/
  index.html      # Single-page app with embedded CSS/JS
  wallpaper.jpg   # Background image
```

## Running the Application

The app runs via the PiDash workflow which executes:
```bash
python backend/app.py
```
Server runs on http://0.0.0.0:5000

## API Endpoints

- `GET /` - Serves index.html
- `GET /wallpaper.jpg` - Background image
- `GET /api/health` - Health check
- `GET /api/events` - Returns merged calendar events (personal + US holidays)
- `GET /api/calendar` - Returns current calendar URLs
- `POST /api/calendar` - Updates calendar URLs (admin only)
- `GET /api/todos` - Returns todo list
- `POST /api/todos` - Adds todo (admin only)
- `PUT /api/todos` - Toggles todo completion (admin only)
- `DELETE /api/todos` - Deletes todo (admin only)

## Environment Variables

- `PUBLIC_ICAL_URL` - (Optional) URL to public iCal calendar feed for personal events

## Frontend Features

- Real-time clock (Asia/Tokyo timezone)
- Weather from Open-Meteo API (Kadena coordinates)
- 6-week calendar grid with events
- USD/JPY exchange rate

## Recent Changes

- 2025-12-28: Configured for Replit environment (port 5000, host 0.0.0.0)
