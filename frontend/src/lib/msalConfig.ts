import { Configuration, PopupRequest } from "@azure/msal-browser";

// Global Azure by default. Microsoft national clouds use a different host, e.g. https://login.microsoftonline.us
const AUTHORITY_HOST = (
  import.meta.env.VITE_AZURE_AUTHORITY_HOST || "https://login.microsoftonline.com"
).replace(/\/$/, "");

export const msalConfig: Configuration = {
  auth: {
    clientId: import.meta.env.VITE_AZURE_CLIENT_ID,
    authority: `${AUTHORITY_HOST}/${import.meta.env.VITE_AZURE_TENANT_ID}`,
    redirectUri: import.meta.env.VITE_REDIRECT_URI || "http://localhost:5173",
  },
  cache: {
    cacheLocation: "sessionStorage",
    storeAuthStateInCookie: false,
  },
};

export const loginRequest: PopupRequest = {
  scopes: ["User.Read", "Mail.Read", "Mail.ReadBasic"],
};

export const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";
