import axios from 'axios';

// Base URL: embed snippet (data-api-base) > VITE_API_BASE_URL > dev proxy path.
export const apiBase = () =>
  (typeof window !== 'undefined' && window.__CHATBOT_API_BASE__) ||
  import.meta.env.VITE_API_BASE_URL ||
  '/api/restaurant';

const http = axios.create({ timeout: 30000 });
http.interceptors.request.use((cfg) => {
  cfg.baseURL = apiBase();
  return cfg;
});

/** Uploaded images come back as /media/...; make them absolute against the API origin. */
export function mediaUrl(src) {
  if (!src) return '';
  if (/^https?:\/\//i.test(src)) return src;
  try {
    return new URL(src, new URL(apiBase(), window.location.href).origin).toString();
  } catch {
    return src;
  }
}

export function errorMessage(err, fallback = 'Something went wrong. Please try again.') {
  const data = err?.response?.data;
  if (data?.detail) return data.detail;
  if (data && typeof data === 'object') {
    const first = Object.values(data)[0];
    if (Array.isArray(first) && first[0]) return String(first[0]);
  }
  return fallback;
}

const get = (url, params) => http.get(url, { params }).then((r) => r.data);
const post = (url, body) => http.post(url, body).then((r) => r.data);

export const sendMessage = (session_id, message) => post('/chat/', { session_id, message });
export const getHistory = (session_id) => get('/chat/history/', { session_id });
export const getInfo = () => get('/info/');
export const getCategories = () => get('/categories/');
export const getMenu = (params) => get('/menu/', params);
export const getRecommendations = () => get('/menu/recommendations/');
export const createBooking = (body) => post('/bookings/', body);
export const getOrder = (code) => get(`/orders/${encodeURIComponent(code)}/`);
export const createOrder = (body) => post('/orders/', body);
export const requestHandoff = (session_id, reason) => post('/handoff/', { session_id, reason });
