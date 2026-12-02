// Settings read from .env (see .env.example). Defaults make local development work out of the box.
export const env = {
  apiUrl: import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1",
  publicAppUrl: import.meta.env.VITE_PUBLIC_APP_URL || "http://localhost:3000",
  paystackKey: import.meta.env.VITE_PAYSTACK_PUBLIC_KEY || "",
};
