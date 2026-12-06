-- ==============================================================================
-- ESG Intelligence AI - Labelled Demo Roles & Authoritative Emission Factors
-- ==============================================================================
USE esg_intelligence_db;

INSERT IGNORE INTO roles (id, name, description, created_at, updated_at) VALUES
  ('role-admin', 'Administrator', 'Full system configuration and user management', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('role-mgr', 'Sustainability Manager', 'Documents, questionnaires, calculations, and workflows', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('role-rev', 'Reviewer', 'Approve/reject answers, resolve conflicts, audit verification', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('role-view', 'Viewer', 'Read-only access to assigned company dashboards and reports', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6));

INSERT IGNORE INTO emission_factors (
  id, name, scope, category, factor_value, factor_unit, activity_unit,
  geography, reporting_period, source, version, effective_from, created_at, updated_at
) VALUES
  ('ef-defra-ng-2024', 'Natural Gas Combustion (Stationary)', 'Scope 1', 'Stationary Combustion', 0.18293, 'tCO2e/MWh', 'MWh', 'Global', '2024', 'DEFRA GHG Conversion Factors', '2024.1', '2024-01-01', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('ef-cea-grid-2024', 'Grid Electricity (India CEA Weighted Average)', 'Scope 2', 'Purchased Electricity Location-Based', 0.716, 'tCO2e/MWh', 'MWh', 'India', '2024', 'CEA CO2 Baseline Database', 'v19.0', '2024-01-01', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('ef-epa-egrid-2024', 'Grid Electricity (US EPA eGRID National Average)', 'Scope 2', 'Purchased Electricity Location-Based', 0.371, 'tCO2e/MWh', 'MWh', 'United States', '2024', 'US EPA eGRID', '2024', '2024-01-01', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6));
