import mongoose from 'mongoose';
import { env } from './env.js';

let listenersRegistered = false;

/**
 * Connect to MongoDB using Mongoose and register lifecycle listeners.
 */
export async function connectDB() {
  mongoose.set('strictQuery', true);

  if (!listenersRegistered) {
    mongoose.connection.on('error', (err) => {
      console.error('MongoDB connection error:', err.message);
    });
    listenersRegistered = true;
  }

  const conn = await mongoose.connect(env.MONGO_URI, {
    serverSelectionTimeoutMS: 3000,
  });
  console.log(`MongoDB connected: ${conn.connection.host}`);
  return conn;
}

export async function disconnectDB() {
  if (mongoose.connection.readyState !== 0) {
    await mongoose.connection.close();
  }
}
