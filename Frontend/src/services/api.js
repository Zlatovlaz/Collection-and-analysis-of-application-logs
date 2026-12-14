import { demoEvents, demoErrors } from '../data/demo';

async function request(path) {
  const response = await fetch(path, { headers: { Accept: 'application/json' } });
  if (!response.ok) {
    const error = new Error(`API ${response.status}: ${response.statusText}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function normalizeEvents(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.items)) return payload.items;
  if (Array.isArray(payload?.events)) return payload.events;
  return [];
}

export async function getHealth() {
  try {
    const data = await request('/health');
    return { online: true, data };
  } catch {
    return { online: false, data: null };
  }
}

export async function getEvents(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') params.set(key, value);
  });

  try {
    const payload = await request(`/api/events${params.size ? `?${params}` : ''}`);
    return { items: normalizeEvents(payload), demo: false, error: null };
  } catch (error) {
    // The current backend may not yet implement GET /api/events.
    return { items: demoEvents, demo: true, error: error.message };
  }
}

export async function getErrorSummary(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') params.set(key, value);
  });

  try {
    const payload = await request(`/api/errors/summary${params.size ? `?${params}` : ''}`);
    return { items: Array.isArray(payload) ? payload : (payload?.items || []), demo: false, error: null };
  } catch (error) {
    return { items: demoErrors, demo: true, error: error.message };
  }
}
