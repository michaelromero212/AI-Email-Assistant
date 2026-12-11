/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_AZURE_CLIENT_ID: string;
  readonly VITE_AZURE_TENANT_ID: string;
  /** Optional. Override for Microsoft national clouds, e.g. https://login.microsoftonline.us */
  readonly VITE_AZURE_AUTHORITY_HOST?: string;
  readonly VITE_REDIRECT_URI?: string;
  readonly VITE_API_BASE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
