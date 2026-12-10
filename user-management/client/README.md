# User Management Frontend (`client`)

React + Vite + Material UI (Modernize UI) frontend for the Django REST RBAC User Management platform.

## Tech Stack
- **React 18** + **Vite 6**
- **Material UI v6** (`@mui/material`, `@mui/icons-material`) + **Plus Jakarta Sans** font
- **Tabler Icons** (`@tabler/icons-react`)
- **React Router DOM v6**
- **Axios** with queued JWT refresh interceptor

## Setup & Running Locally

1. **Start the Django backend** (from `../server`) on `http://localhost:8000` (see `../server/README.md`).
2. **Install dependencies** inside `client`:
   ```bash
   npm install
   ```
3. **Configure environment (optional):**
   ```bash
   cp .env.example .env
   ```
   Default `VITE_API_URL=/api/v1` works directly with the Vite dev proxy (`/api` -> `http://localhost:8000`).
4. **Start the development server:**
   ```bash
   npm run dev
   ```
   Open `http://localhost:5173`.
5. **Create a production build:**
   ```bash
   npm run build
   ```

## Demo Accounts (from backend `seed_rbac`)
- **Admin:** `admin@example.com` / `Admin@12345`
- **Manager:** `manager@example.com` / `Manager@12345`
- **User:** `user@example.com` / `User@12345`

## Routes & RBAC Integration Slots
- `/auth/login`, `/auth/register`, `/403` — Blank layout (public / access denied)
- `/dashboard`, `/profile` — Protected Modernize shell
- `/users` (`users.view`), `/roles` (`roles.view`), `/audit-logs` (`audit.view`) — Permission-gated route slots and sidebar links ready for Person 3's views.
