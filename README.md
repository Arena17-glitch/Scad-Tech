<<<<<<< HEAD
# TimeShift Calendar (MERN Stack)

A full-stack **MERN** (MongoDB, Express, React, Node.js) calendar and clock application that displays the current time and date alongside an interactive monthly calendar, and lets you add or subtract seconds via a text box to shift the active time and date persistently.

---

## Features

- **Live Date & Ticking Clock:** Displays the active weekday, full date, and ticking time (`HH:MM:SS`) with a 12-hour / 24-hour toggle and local timezone label.
- **Add Seconds Text Box:** Enter positive or negative whole seconds (for example `60`, `3600`, `86400`, or `-300`) to move the time and date forward or backward across minute, hour, day, month, and year boundaries.
- **Live Preview:** Previews the resulting date and time as you type before applying the shift.
- **Quick Shift Presets & Reset:** One-click buttons for `+10s`, `+1 min`, `+1 hr`, `+1 day`, `+7 days`, `-1 hr`, `-1 day`, and **Reset to Real Time**.
- **Interactive Monthly Calendar:**
  - Highlights the **Active** shifted date and marks **Real** today separately whenever an offset is active.
  - Automatically navigates to the new month/year when added seconds change the date.
  - Supports month/year navigation (`«`, `‹`, `›`, `»`), **Jump to Active Date**, and clicking any day to inspect its day difference from the active date.
- **MongoDB Persistence & Shift History:** Saves `offsetSeconds` and up to the latest 30 adjustment entries in MongoDB so your shifted clock and history survive page reloads and server restarts.

---

## Tech Stack

- **Frontend:** React 19, Vite 6, React Router DOM 7 (`client/`)
- **Backend:** Node.js, Express 4, Zod validation, Helmet, CORS, Express Rate Limit (`server/`)
- **Database:** MongoDB + Mongoose 8 (`mern_calendar` database, `clockstates` collection)
- **Testing:** Node.js built-in test runner (`node --test`)

---

## Project Structure

```text
calender/
├── package.json                       # Root scripts (dev, build, test, install:all)
├── docker-compose.yml                 # Optional MongoDB 7 Docker configuration
├── client/                            # React + Vite frontend (:5173)
│   ├── .env                           # VITE_API_URL=/api/v1
│   ├── vite.config.js                 # Proxies /api requests to http://localhost:5000
│   └── src/
│       ├── App.jsx                    # Main layout and route setup
│       ├── main.jsx                   # React entry point
│       ├── index.css                  # Application styling
│       ├── api/
│       │   ├── client.js              # Fetch wrapper for /api/v1
│       │   └── calendar.api.js        # Calendar API calls
│       ├── components/
│       │   └── Navbar.jsx             # Top bar with live MongoDB status
│       ├── pages/
│       │   └── HomePage.jsx           # Clock hero, seconds form, history, calendar grid
│       └── utils/
│           └── calendarUtils.js       # 6x7 month grid builder, validation, formatters
└── server/                            # Express + Mongoose API (:5000)
    ├── .env                           # PORT, MONGO_URI, CLIENT_URL
    ├── tests/
    │   ├── app.test.js                # AppError unit tests
    │   ├── timeOffset.test.js         # Date offset boundary tests
    │   └── calendar.api.test.js       # Calendar API + MongoDB integration tests
    └── src/
        ├── app.js                     # Express app, middleware, /api/v1 router
        ├── server.js                  # DB connection, HTTP server, graceful shutdown
        ├── config/
        │   ├── db.js                  # Mongoose connect/disconnect helpers
        │   └── env.js                 # Zod environment variable validation
        ├── controllers/
        │   └── calendar.controller.js # Clock state, add-seconds, reset, clear history
        ├── middleware/
        │   ├── errorHandler.js        # 404 & centralized error formatter
        │   └── validate.js            # Zod request validation middleware
        ├── models/
        │   └── ClockState.js          # Mongoose schema for offsetSeconds & history
        ├── routes/
        │   ├── index.js               # Mounts /health and /calendar
        │   ├── health.routes.js       # API & MongoDB health endpoint
        │   └── calendar.routes.js     # Calendar routes & Zod input schemas
        └── utils/
            ├── AppError.js            # Operational HTTP error class
            ├── asyncHandler.js        # Async route error wrapper
            └── timeOffset.js          # Safe integer second offset calculation
```

---

## How Time Shifting Works

1. On load, `HomePage.jsx` requests `GET /api/v1/calendar/state`.
2. The Express backend reads (or initializes) the `default` document in MongoDB's `clockstates` collection and returns `offsetSeconds`, `serverNow`, `adjustedNow`, and `history`.
3. The frontend computes `clockSkewMs = serverNow - Date.now()` and updates every `250ms` using:
   ```text
   activeDate = Date.now() + clockSkewMs + offsetSeconds * 1000
   ```
   This keeps the clock ticking smoothly in real time on top of whatever second offset is stored.
4. Submitting seconds in `#seconds-input` (or clicking a preset) sends `POST /api/v1/calendar/add-seconds` with `{ seconds }`.
5. Zod validates that `seconds` is a whole integer, and `computeAdjustedDate` verifies the cumulative offset stays within `±3,153,600,000` seconds (`±100` years).
6. The updated `offsetSeconds` and history entry are saved to MongoDB and returned to the UI, which updates the clock, date, history list, and calendar month/day highlight.

---

## Database Schema (`ClockState`)

Stored in database `mern_calendar`, collection `clockstates` (`server/src/models/ClockState.js`):

| Field | Type | Description |
| --- | --- | --- |
| `key` | `String` (unique) | Clock identifier (`"default"`) |
| `offsetSeconds` | `Number` | Cumulative offset in seconds added to real time (`0` by default) |
| `history` | `Array` | Up to 30 most recent entries (`deltaSeconds`, `totalOffsetSeconds`, `resultingIso`, `action`, `appliedAt`) |
| `createdAt` / `updatedAt` | `Date` | Managed automatically by Mongoose timestamps |

---

## API Reference

Base URL: `/api/v1`

| Method | Endpoint | Body | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | — | Returns API status, MongoDB connection state, and uptime |
| `GET` | `/api/v1/calendar/state` | — | Returns current `offsetSeconds`, `serverNow`, `adjustedNow`, and `history` |
| `POST` | `/api/v1/calendar/add-seconds` | `{ "seconds": 3600 }` | Adds positive or negative integer seconds and persists the shift |
| `POST` | `/api/v1/calendar/reset` | — | Resets `offsetSeconds` to `0` and logs a `reset` entry |
| `DELETE` | `/api/v1/calendar/history` | — | Clears the saved shift history without resetting `offsetSeconds` |

---

## Environment Configuration

- **`server/.env`**
  ```env
  NODE_ENV=development
  PORT=5000
  MONGO_URI=mongodb://127.0.0.1:27017/mern_calendar
  CLIENT_URL=http://localhost:5173
  ```
- **`client/.env`**
  ```env
  VITE_API_URL=/api/v1
  ```

---

## Running Manually

### 1. Ensure MongoDB is running
Verify the local Windows MongoDB service is running on port `27017`:

```powershell
Get-Service MongoDB
# If stopped:
Start-Service MongoDB
```

### 2. Install dependencies (if not already installed)
```powershell
cd C:\Users\Admin\OneDrive\Desktop\Scad\calender
npm run install:all
```

### 3. Start the application
```powershell
cd C:\Users\Admin\OneDrive\Desktop\Scad\calender
npm run dev
```

- **Frontend:** http://localhost:5173/
- **Backend Health Check:** http://localhost:5000/api/v1/health

### 4. Other useful commands (from `calender/`)
- `npm run dev:server` — Run only the Express API (`node --watch src/server.js`)
- `npm run dev:client` — Run only the Vite frontend (`vite`)
- `npm test` — Run all server unit and MongoDB API integration tests
- `npm run build` — Build the production frontend bundle into `client/dist`
- `npm start` — Run the Express server without `--watch`

---

## Viewing Database Values

- **MongoDB Compass:** Connect to `mongodb://127.0.0.1:27017`, open database **`mern_calendar`**, and view collection **`clockstates`**.
- **PowerShell (via Mongoose):**
  ```powershell
  cd C:\Users\Admin\OneDrive\Desktop\Scad\calender\server
  node -e "import('dotenv/config').then(async () => { const { default: m } = await import('mongoose'); await m.connect(process.env.MONGO_URI); const docs = await m.connection.db.collection('clockstates').find().toArray(); console.log(JSON.stringify(docs, null, 2)); await m.disconnect(); })"
  ```
- **API Endpoint:** Visit http://localhost:5000/api/v1/calendar/state in your browser.
=======
# MERN Number Calculator

A beginner-friendly MERN stack project with five selectable numbers (10, 20, 30, 40, 50).

## Features
- Select two or more numbers using checkboxes.
- Automatically displays the selected numbers and their sum.
- Convert the sum to hexadecimal using the Express/Node.js backend.
- Save each conversion to MongoDB.
- View previous calculations.

## Requirements
- Node.js 18+
- MongoDB Community Server running locally, or a MongoDB Atlas connection string.

## Project structure
```text
mern-number-calculator/
├── backend/
│   ├── models/Calculation.js
│   ├── routes/calculator.js
│   ├── .env.example
│   ├── package.json
│   └── server.js
└── frontend/
    ├── src/App.jsx
    ├── src/App.css
    ├── src/main.jsx
    ├── index.html
    └── package.json
```

## 1. Configure and run the backend

Open a terminal in the `backend` folder:

```bash
npm install
```

Copy `.env.example` to `.env` and update `MONGO_URI` if needed.

Default local MongoDB URI:
```env
MONGO_URI=mongodb://127.0.0.1:27017/mern_calculator
```

Start the backend:
```bash
npm run dev
```

The API runs at `http://localhost:5000`.

## 2. Run the frontend

Open a second terminal in the `frontend` folder:

```bash
npm install
npm run dev
```

Open the local URL printed by Vite (usually `http://localhost:5173`).

## API endpoints
- `POST /api/calculator/convert` — accepts `{ "numbers": [10, 20] }`, calculates the sum, converts it to hexadecimal and saves the record.
- `GET /api/calculator/history` — returns saved calculations.

## Push to GitHub

From the project root:

```bash
git init
git add .
git commit -m "Initial commit: MERN number calculator"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Do not commit your real `.env` file. It is excluded by `.gitignore`.
>>>>>>> 74f7850f91056f05dd86321814f61c3ffa0eb9a5c59c3eef39cedd022f0ed3eb
