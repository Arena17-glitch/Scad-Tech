import mongoose from 'mongoose';
import app from './app.js';
import { connectDB, disconnectDB } from './config/db.js';
import { env } from './config/env.js';

let server;
let retryTimer;

async function ensureDatabaseConnection() {
  if (mongoose.connection.readyState === 1 || mongoose.connection.readyState === 2) {
    return;
  }
  try {
    await connectDB();
  } catch (err) {
    console.warn(
      `MongoDB unavailable (${err.message}). API is running without persistence; retrying in 10s.`
    );
  }
}

async function start() {
  server = app.listen(env.PORT, () => {
    console.log(`API running on http://localhost:${env.PORT} (${env.NODE_ENV})`);
  });

  await ensureDatabaseConnection();
  retryTimer = setInterval(() => {
    if (mongoose.connection.readyState === 0) {
      ensureDatabaseConnection();
    }
  }, 10_000);
  retryTimer.unref?.();
}

async function shutdown(signal) {
  console.log(`Received ${signal}. Closing server...`);
  if (retryTimer) {
    clearInterval(retryTimer);
  }
  if (server) {
    await new Promise((resolve) => server.close(resolve));
  }
  await disconnectDB();
  process.exit(0);
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));

start().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
