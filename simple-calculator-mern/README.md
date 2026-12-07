# MERN Calculator

Simple full-stack calculator built with **MongoDB**, **Express**, **React (Vite)**, and **Node.js** from the MERN stack template.

## Features

- **Interactive Calculator**: Supports `+`, `−`, `×`, `÷`, `%` (percentage), `±` (sign toggle), decimal input, backspace, clear, expression chaining, and full keyboard input (`0-9`, `+ - * / % ( )`, `Enter`/`=`, `Backspace`, `Esc`/`C`).
- **Safe Server-Side Evaluation**: Recursive-descent parser in `server/src/utils/calculator.js` (no `eval`) with Zod validation and clean error handling (e.g. division by zero).
- **MongoDB Calculation History**: Persists evaluated calculations to MongoDB, supports guest history or account-scoped history when signed in, click-to-reuse entries, delete single entry, and clear all.

## Quick Start

1. **Install dependencies**
   ```bash
   npm run install:all
   ```

2. **Configure environment variables**
   - `server/.env` and `client/.env` are pre-configured from `.env.example` (update `JWT_SECRET` for production).

3. **Start MongoDB** (if using Docker)
   ```bash
   docker compose up -d
   ```

4. **Run development servers** (API on `:5001`, Web on `:5173`)
   ```bash
   npm run dev
   ```

## Tests

```bash
npm test
```
