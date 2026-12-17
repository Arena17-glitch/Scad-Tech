# MERN Number Calculator (Decimal to Hexadecimal) — Project Document

**Project Type:** Full-Stack Web Application (MERN Stack)  
**Repository:** `Bhagubhai-SCAD-IT-INTERNSHIP/Number-Conversion-decimal-to-hexadecimal-MERN-stack`  
**Stack:** MongoDB (Mongoose), Express.js, React (Vite), Node.js  

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Features](#2-features)
3. [Project Structure](#3-project-structure)
4. [System Architecture & Data Flow](#4-system-architecture--data-flow)
5. [Dependencies & Tech Stack](#5-dependencies--tech-stack)
6. [How It Is Built (Implementation Details)](#6-how-it-is-built-implementation-details)
7. [API Reference](#7-api-reference)
8. [Step-by-Step Setup & Running Guide](#8-step-by-step-setup--running-guide)
9. [Troubleshooting Guide](#9-troubleshooting-guide)
10. [Output & Screenshots](#10-output--screenshots)

---

## 1. Project Overview

The **MERN Number Calculator** is a beginner-friendly full-stack web application that lets users select two or more predefined decimal numbers (`10`, `20`, `30`, `40`, `50`), calculates their sum in real time, converts that decimal sum into **hexadecimal (Base 16)** on the Node.js/Express backend, persists each conversion in **MongoDB**, and displays a live history of previous calculations.

---

## 2. Features

- **Interactive Number Selection:** Checkboxes for five values (`10`, `20`, `30`, `40`, `50`) with visual active-state highlighting.
- **Live Sum Preview:** Displays selected numbers (e.g., `10 + 40`) and automatically calculates their decimal sum on the client.
- **Input Guarding:** Requires at least two distinct numbers before enabling **Convert to Hexadecimal**.
- **Backend Decimal-to-Hexadecimal Conversion:** Validates input on the Express server and converts the sum using `sum.toString(16).toUpperCase()`.
- **MongoDB Persistence:** Stores every calculation (`numbers`, `sum`, `hexadecimal`, and timestamps) in MongoDB via Mongoose.
- **Calculation History:** Automatically loads and refreshes the latest 50 saved calculations (newest first).

---

## 3. Project Structure

```text
Number-Conversion-decimal-to-hexadecimal-MERN-stack/
├── backend/
│   ├── models/
│   │   └── Calculation.js      # Mongoose schema for saved calculations
│   ├── routes/
│   │   └── calculator.js       # /convert (POST) and /history (GET) API routes
│   ├── .env.example            # Environment variable template (PORT, MONGO_URI)
│   ├── package.json            # Backend dependencies and scripts
│   ├── package-lock.json
│   └── server.js               # Express app, CORS, MongoDB connection & startup
├── frontend/
│   ├── src/
│   │   ├── App.css             # Responsive card & grid styling
│   │   ├── App.jsx             # Calculator UI, state, and API fetch calls
│   │   └── main.jsx            # React DOM entry point
│   ├── index.html              # HTML shell
│   ├── package.json            # Frontend dependencies and Vite scripts
│   ├── package-lock.json
│   └── vite.config.js          # Vite React plugin configuration
├── .gitignore                  # Excludes node_modules, .env, dist, and logs
├── PROJECT_DOCUMENT.md         # This project documentation
└── README.md                   # Quick-start overview
```

---

## 4. System Architecture & Data Flow

```mermaid
flowchart LR
    U["User Browser (React UI @ :5173)"] -->|"Select checkboxes (e.g. 10, 40)"| C["Live Sum Preview (50)"]
    U -->|"POST /api/calculator/convert"| E["Express API (:5000)"]
    E -->|"Validate numbers & compute hex"| M["Mongoose Model (Calculation)"]
    M -->|"Save document"| DB[("MongoDB")]
    DB -->|"Return saved record (201 Created)"| E
    E -->|"JSON { sum, hexadecimal, calculation }"| U
    U -->|"GET /api/calculator/history"| E
```

---

## 5. Dependencies & Tech Stack

### Runtime Prerequisites
- **Node.js** `18+` (with `npm`)
- **MongoDB** (either MongoDB Community Server running locally on `127.0.0.1:27017` or a **MongoDB Atlas** cluster URI)

### Backend Dependencies (`backend/package.json`)

| Package | Version | Purpose |
| :--- | :--- | :--- |
| `express` | `^4.21.2` | HTTP web framework and API routing |
| `mongoose` | `^8.9.5` | MongoDB ODM, schema definition, and validation |
| `cors` | `^2.8.5` | Enables cross-origin requests from `http://localhost:5173` |
| `dotenv` | `^16.4.7` | Loads `PORT`, `MONGO_URI`, and `CLIENT_ORIGIN` from `.env` |
| `nodemon` *(dev)* | `^3.1.9` | Auto-restarts the backend server during development |

### Frontend Dependencies (`frontend/package.json`)

| Package | Version | Purpose |
| :--- | :--- | :--- |
| `react` | `^18.3.1` | Component-based UI library |
| `react-dom` | `^18.3.1` | Renders React components into `#root` |
| `vite` *(dev)* | `^6.0.7` | Fast development server and production bundler |
| `@vitejs/plugin-react` *(dev)* | `^4.3.4` | Enables React Fast Refresh and automatic JSX transform |

---

## 6. How It Is Built (Implementation Details)

### 6.1 Database Schema (`backend/models/Calculation.js`)
Defines a Mongoose `calculationSchema` with `timestamps: true` (`createdAt`, `updatedAt`):
- `numbers`: `[Number]` (required) — the selected numbers array
- `sum`: `Number` (required) — decimal total of `numbers`
- `hexadecimal`: `String` (required) — uppercase Base 16 representation of `sum`

### 6.2 Express Server (`backend/server.js`)
- Uses ES Modules (`"type": "module"` in `package.json`).
- Loads environment variables via `dotenv.config()`.
- Configures CORS to allow `process.env.CLIENT_ORIGIN || "http://localhost:5173"`.
- Mounts health route `GET /` and calculator routes at `/api/calculator`.
- Connects to `process.env.MONGO_URI` via `mongoose.connect(...)` before listening on `PORT` (`5000` by default). Exits with code `1` if `MONGO_URI` is missing or connection fails.

### 6.3 API Validation & Hex Conversion (`backend/routes/calculator.js`)
- Enforces `ALLOWED_NUMBERS = [10, 20, 30, 40, 50]`.
- Checks that `numbers` is an array of at least 2 **unique** integers from `ALLOWED_NUMBERS`.
- Computes:
  - `sum = numbers.reduce((total, number) => total + number, 0)`
  - `hexadecimal = sum.toString(16).toUpperCase()`
- Saves the document via `Calculation.create({ numbers, sum, hexadecimal })` and returns status `201`.

### 6.4 React User Interface (`frontend/src/App.jsx` & `App.css`)
- **State:** `selected`, `hexadecimal`, `history`, `loading`, and `error`.
- **On Mount (`useEffect`):** Calls `GET ${API_URL}/api/calculator/history` (`VITE_API_URL` or `http://localhost:5000`).
- **Conversion:** Sends `POST ${API_URL}/api/calculator/convert` with `{ numbers: selected }`, displays the returned Base 16 result inside `.hex-result`, and refreshes history.
- **Responsive Design (`App.css`):** Uses a centered `760px` max-width layout, CSS Grid for the 5 number buttons (collapsing to 2 columns below `520px`), and `:has(input:checked)` styling.

---

## 7. API Reference

| Method | Endpoint | Request Body | Success Response |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | — | `"MERN Number Conversion API is running!"` (`200`) |
| `POST` | `/api/calculator/convert` | `{ "numbers": [10, 40] }` | `{ "selectedNumbers": [10, 40], "sum": 50, "hexadecimal": "32", "calculation": { ... } }` (`201`) |
| `GET` | `/api/calculator/history` | — | Array of up to 50 recent `Calculation` documents (`200`) |

**Validation Error (`400`):** Returned when fewer than 2 numbers, duplicate numbers, or numbers outside `[10, 20, 30, 40, 50]` are sent:
```json
{
  "message": "Select at least two different valid numbers."
}
```

---

## 8. Step-by-Step Setup & Running Guide

### Step 1: Clone the Repository
```bash
git clone https://github.com/Bhagubhai-SCAD-IT-INTERNSHIP/Number-Conversion-decimal-to-hexadecimal-MERN-stack.git
cd Number-Conversion-decimal-to-hexadecimal-MERN-stack
```

### Step 2: Configure & Start the Backend (Terminal 1)
1. Navigate to `backend` and install dependencies:
   ```bash
   cd backend
   npm install
   ```
2. Create `.env` from `.env.example`:
   ```bash
   # Windows PowerShell
   Copy-Item .env.example .env

   # macOS / Linux
   cp .env.example .env
   ```
3. Configure `backend/.env`:
   - **Local MongoDB:**
     ```env
     PORT=5000
     MONGO_URI=mongodb://127.0.0.1:27017/mern_calculator
     ```
   - **Or MongoDB Atlas:** Replace `MONGO_URI` with your Atlas SRV connection string and ensure your current IP address is whitelisted under **Network Access** in MongoDB Atlas.
4. Start the backend server:
   ```bash
   npm run dev
   ```
   Expected console output:
   ```text
   MongoDB connected successfully.
   Backend server running at http://localhost:5000
   ```

### Step 3: Start the Frontend (Terminal 2)
1. Open a second terminal and navigate to `frontend`:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
2. Open the local Vite URL printed in the terminal (default: `http://localhost:5173/`).

### Step 4: Test the Application
1. Select two or more checkboxes (for example, `10` and `40`).
2. Verify **Selected numbers** shows `10 + 40` and **Sum** shows `50`.
3. Click **Convert to Hexadecimal** — the green result card displays **`32`** (`Base 16`), and the record appears at the top of **Calculation history**.

---

## 9. Troubleshooting Guide

- **Blank frontend page (`React is not defined`):** Ensure `frontend/vite.config.js` is present with `@vitejs/plugin-react` enabled.
- **CORS blocked in browser:** Verify the frontend is running on `http://localhost:5173` (or set `CLIENT_ORIGIN` in `backend/.env` to match your frontend origin).
- **`MongoDB` connection refused (`127.0.0.1:27017`):** Start the local MongoDB service (e.g., `Start-Service -Name "MongoDB"` in an Administrator PowerShell on Windows) or switch `MONGO_URI` to MongoDB Atlas.
- **MongoDB Atlas `IP whitelist` or `querySrv ECONNREFUSED`:** Add your current public IP in MongoDB Atlas → **Network Access**; if your local DNS blocks SRV lookups, switch your system DNS to `8.8.8.8` / `1.1.1.1`.

---

## 10. Output & Screenshots

> **Note:** Add your captured screenshots inside `docs/screenshots/` (after running locally with MongoDB connected) using the filenames below:

### 10.1 Backend Running (`http://localhost:5000`)
Expected response on `GET /`:
```text
MERN Number Conversion API is running!
```

### 10.2 Example Conversion Output (`10 + 40 = 50 -> 32`)
Expected JSON response from `POST /api/calculator/convert`:
```json
{
  "selectedNumbers": [10, 40],
  "sum": 50,
  "hexadecimal": "32",
  "calculation": {
    "_id": "...",
    "numbers": [10, 40],
    "sum": 50,
    "hexadecimal": "32",
    "createdAt": "2026-12-15T..."
  }
}
```

### 10.3 UI Screenshots Checklist
*(Capture and place PNGs at these paths if submitting visual screenshots with the repository:)*
- `docs/screenshots/01-calculator-initial.png` — Calculator UI with checkboxes (`10, 20, 30, 40, 50`) and empty/loaded history
- `docs/screenshots/02-hex-conversion-result.png` — Selected numbers, live Sum, Hexadecimal result card (`Base 16`), and saved MongoDB history list
- `docs/screenshots/03-backend-terminal.png` — Backend terminal showing `MongoDB connected successfully.` and `Backend server running at http://localhost:5000`
