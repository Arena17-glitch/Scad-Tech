import { apiFetch } from './client.js';

export const calendarApi = {
  getState: () => apiFetch('/calendar/state'),
  addSeconds: (seconds) =>
    apiFetch('/calendar/add-seconds', {
      method: 'POST',
      body: JSON.stringify({ seconds }),
    }),
  reset: () =>
    apiFetch('/calendar/reset', {
      method: 'POST',
    }),
  clearHistory: () =>
    apiFetch('/calendar/history', {
      method: 'DELETE',
    }),
};

