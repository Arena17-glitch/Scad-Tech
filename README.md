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
