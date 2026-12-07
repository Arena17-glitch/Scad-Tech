import { apiFetch } from './client.js';

export const recordsApi = {
  list: () => apiFetch('/records'),
};
