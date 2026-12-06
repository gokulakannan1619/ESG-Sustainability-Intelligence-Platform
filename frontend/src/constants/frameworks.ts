export const SUPPORTED_FRAMEWORKS = [
  { id: 'BRSR', name: 'SEBI BRSR', version: '2023 Core' },
  { id: 'GRI', name: 'GRI Universal Standards', version: '2021' },
  { id: 'IFRS S1', name: 'ISSB IFRS S1', version: '2023' },
  { id: 'IFRS S2', name: 'ISSB IFRS S2', version: '2023' },
  { id: 'ESRS', name: 'EU ESRS Set 1', version: '2023' },
  { id: 'GHG Protocol', name: 'GHG Protocol Corporate', version: 'Rev. 2015' },
] as const;

export const UNIT_TO_BASE_MULTIPLIER: Record<string, { baseUnit: string; factor: number }> = {
  kWh: { baseUnit: 'MWh', factor: 0.001 },
  MWh: { baseUnit: 'MWh', factor: 1 },
  GWh: { baseUnit: 'MWh', factor: 1000 },
  L: { baseUnit: 'L', factor: 1 },
  kL: { baseUnit: 'L', factor: 1000 },
  kg: { baseUnit: 'kg', factor: 1 },
  tonne: { baseUnit: 'kg', factor: 1000 },
  m3: { baseUnit: 'm3', factor: 1 },
};
