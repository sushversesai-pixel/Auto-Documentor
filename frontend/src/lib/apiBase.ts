/** Backend API origin (no trailing slash). Set NEXT_PUBLIC_API_URL when deploying. */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");
