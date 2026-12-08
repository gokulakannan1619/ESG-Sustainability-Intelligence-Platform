export const env = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  appTitle: import.meta.env.VITE_APP_TITLE ?? 'ESG Intelligence AI',
} as const;
