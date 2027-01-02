/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
  readonly VITE_S4_E2E_BASE_URL?: string
  readonly VITE_S4_E2E_EMAIL?: string
  readonly VITE_S4_E2E_PASSWORD?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
