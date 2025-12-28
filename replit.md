# Section Chief Dashboard

A Flask-based dashboard application designed for 24/7 display on a Raspberry Pi. Shows time, weather (Kadena, Okinawa), calendar events, custom task lists, and USD/JPY exchange rate.

## Overview

- **Purpose**: Personal dashboard for continuous display showing time, weather, calendar events, tasks (Inbounds/Inbox), and exchange rate
- **Current State**: Fully functional with custom task management system

## Tech Stack

- **Backend**: Flask 3.x (Python 3.11), PostgreSQL database
- **Frontend**: Vanilla JavaScript (ES6+), embedded in HTML
- **Database**: PostgreSQL (Replit managed)
- **Calendar parsing**: icalendar
- **HTTP client**: requests

## Project Structure

```
backend/
  app.py          # Flask API server with task management
static/
  index.html      # Dashboard single-page app
  wallpaper.jpg   # Background image
templates/
  login.html      # Admin login page
  admin.html      # Task management interface
```

## Running the Application

The app runs via the PiDash workflow which executes:
```bash
python backend/app.py
```
Server runs on http://0.0.0.0:5000

## API Endpoints

- `GET /` - Serves dashboard
- `GET /wallpaper.jpg` - Background image
- `GET /api/health` - Health check
- `GET /api/events` - Returns merged calendar events (personal + US holidays)
- `GET /api/tasks` - Returns inbounds (personnel) and inbox tasks

### Admin Routes (requires login)
- `GET /admin/login` - Login page
- `GET /admin` - Task management interface
- `POST /admin/inbounds` - Add incoming personnel (arrival date, name, AFSC, sponsor)
- `POST /admin/inbounds/<id>/arrived` - Mark personnel as arrived
- `POST /admin/inbounds/<id>/delete` - Delete inbound record
- `POST /admin/tasks` - Add inbox task
- `POST /admin/tasks/<id>/complete` - Mark task complete
- `POST /admin/tasks/<id>/delete` - Delete task

## Environment Variables

- `DATABASE_URL` - PostgreSQL connection string (auto-configured)
- `ADMIN_PASSWORD` - **Required** - Password for admin task management
- `PUBLIC_ICAL_URL` - (Optional) URL to iCal calendar feed
- `SESSION_SECRET` - (Optional) Flask session secret

## Frontend Features

- Real-time clock (Asia/Tokyo timezone)
- Weather from Open-Meteo API (Kadena coordinates: 26.3556, 127.767)
- 6-week calendar grid with events from iCloud and US holidays
- Two task panels: Inbounds and Inbox (managed via /admin)
- USD/JPY exchange rate

## Raspberry Pi Deployment

For 24/7 display on a Raspberry Pi:
1. Deploy this app to Replit (production)
2. On the Pi, set up Chromium in kiosk mode pointing to the deployed URL
3. Manage tasks remotely via the /admin interface from any device

## Recent Changes

- 2025-12-28: Added calendar feed configuration to Settings (two iCal URLs with custom names)
- 2025-12-28: Added Settings panel in admin to configure timezone and weather location
- 2025-12-28: Dashboard now dynamically loads settings from database on startup
- 2025-12-28: Added custom task management system with PostgreSQL storage
- 2025-12-28: Created admin interface for adding/completing/deleting tasks
- 2025-12-28: Replaced Todoist integration with local database
- 2025-12-28: Configured for Replit environment (port 5000, host 0.0.0.0)
