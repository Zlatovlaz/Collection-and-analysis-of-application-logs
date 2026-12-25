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

// Demo data is an explicit opt-in (?demo=1 in the page URL), never a silent
// fallback: a real API failure (401, 500, ...) must stay visible instead of
// being masked by fake events.
export function isDemoMode() {
  return new URLSearchParams(window.location.search).get('demo') === '1';
}

function buildParams(filters) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '' && value !== 'ALL') {
      params.set(key, value);
    }
  });
  return params;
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
  const params = buildParams(filters);

  try {
    const payload = await request(`/api/events${params.size ? `?${params}` : ''}`);
    return {
      items: normalizeEvents(payload),
      has_more: Boolean(Array.isArray(payload) ? false : payload?.has_more),
      limit: Array.isArray(payload) ? undefined : payload?.limit,
      offset: Array.isArray(payload) ? undefined : payload?.offset,
      demo: false,
      error: null,
    };
  } catch (error) {
    if (isDemoMode()) {
      return { items: demoEvents, has_more: false, limit: filters.limit, offset: filters.offset ?? 0, demo: true, error: error.message };
    }
    return { items: [], has_more: false, limit: filters.limit, offset: filters.offset ?? 0, demo: false, error: error.message };
  }
}

export async function getErrorSummary(filters = {}) {
  const params = buildParams(filters);

  try {
    const payload = await request(`/api/errors/summary${params.size ? `?${params}` : ''}`);
    return { items: Array.isArray(payload) ? payload : (payload?.items || []), demo: false, error: null };
  } catch (error) {
    if (isDemoMode()) {
      return { items: demoErrors, demo: true, error: error.message };
    }
    return { items: [], demo: false, error: error.message };
  }
}
