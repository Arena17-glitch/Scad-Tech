import { apiFetch } from './client.js';

export const calculationsApi = {
  list: () => apiFetch('/calculations'),
  evaluate: (expression) =>
    apiFetch('/calculations', {
      method: 'POST',
      body: JSON.stringify({ expression }),
    }),
  remove: (id) =>
    apiFetch(`/calculations/${id}`, {
      method: 'DELETE',
    }),
  clear: () =>
    apiFetch('/calculations', {
      method: 'DELETE',
    }),
};
