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

INSERT IGNORE INTO companies (
  id, name, industry, location, reporting_period, frameworks_json, description, is_demo, created_at, updated_at
) VALUES
  ('11111111-1111-4111-8111-000000000001', 'Tata Consultancy Services Limited (TCS)', 'Information Technology & Digital Services', 'Mumbai, Maharashtra, India', 'FY 2024-25', '["BRSR","GRI","IFRS S1","IFRS S2","GHG Protocol"]', 'NSE: TCS | Global IT services and consulting leader headquartered in Mumbai with net-zero 2030 Scope 1+2 targets.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000002', 'Reliance Industries Limited (RIL)', 'Energy, Petrochemicals & Retail', 'Mumbai, Maharashtra, India', 'FY 2024-25', '["BRSR","GRI","IFRS S2","GHG Protocol"]', 'NSE: RELIANCE | Diversified conglomerate spanning O2C refining, Jio digital services, and green energy gigafactories.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000003', 'Infosys Limited', 'Information Technology & Consulting', 'Bengaluru, Karnataka, India', 'FY 2024-25', '["BRSR","GRI","IFRS S1","IFRS S2","ESRS","GHG Protocol"]', 'NSE: INFY | Carbon-neutral IT services leader headquartered in Bengaluru with 100% renewable electricity initiatives.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000004', 'HDFC Bank Limited', 'Banking & Financial Services', 'Mumbai, Maharashtra, India', 'FY 2024-25', '["BRSR","GRI","IFRS S1","IFRS S2","GHG Protocol"]', 'NSE: HDFCBANK | India''s largest private sector bank reporting financed emissions and branch energy efficiency under BRSR.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000005', 'ITC Limited', 'FMCG, Paperboards & Agribusiness', 'Kolkata, West Bengal, India', 'FY 2024-25', '["BRSR","GRI","IFRS S2","GHG Protocol"]', 'NSE: ITC | Water-positive, carbon-positive, and solid-waste-recycling-positive Indian conglomerate.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000006', 'Mahindra & Mahindra Limited', 'Automotive & Farm Equipment', 'Mumbai, Maharashtra, India', 'FY 2024-25', '["BRSR","GRI","IFRS S1","IFRS S2","GHG Protocol"]', 'NSE: M&M | Leading Indian EV, SUV, and tractor manufacturer committed to Science Based Targets (SBTi).', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000007', 'Larsen & Toubro Limited (L&T)', 'Engineering, Construction & Infrastructure', 'Mumbai, Maharashtra, India', 'FY 2024-25', '["BRSR","GRI","IFRS S2","GHG Protocol"]', 'NSE: LT | EPC, heavy engineering, and green hydrogen infrastructure leader across India.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000008', 'Wipro Limited', 'Information Technology & Sustainability Services', 'Bengaluru, Karnataka, India', 'FY 2024-25', '["BRSR","GRI","IFRS S1","IFRS S2","ESRS","GHG Protocol"]', 'NSE: WIPRO | Global IT consulting firm headquartered in Bengaluru targeting net-zero GHG emissions by 2040.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000009', 'Bharti Airtel Limited', 'Telecommunications & Digital Infrastructure', 'Gurugram, Haryana, India', 'FY 2024-25', '["BRSR","GRI","IFRS S2","GHG Protocol"]', 'NSE: BHARTIARTL | Pan-India telecom operator solarizing cell towers and optimizing Nxtra data center PUE.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('11111111-1111-4111-8111-000000000010', 'Adani Green Energy Limited (AGEL)', 'Renewable Energy & Power Generation', 'Ahmedabad, Gujarat, India', 'FY 2024-25', '["BRSR","GRI","IFRS S1","IFRS S2","GHG Protocol"]', 'NSE: ADANIGREEN | India''s largest renewable energy developer operating utility-scale solar and wind parks.', 0, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6));

INSERT IGNORE INTO facilities (
  id, company_id, name, location, facility_type, production_info, reporting_boundary, created_at, updated_at
) VALUES
  ('22222222-2222-4222-8222-000000000001', '11111111-1111-4111-8111-000000000001', 'TCS Sahyadri Park Campus', 'Pune, Maharashtra, India', 'IT Delivery Campus', '50,000+ seat green-certified delivery center', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000002', '11111111-1111-4111-8111-000000000001', 'TCS Siruseri Technopark', 'Chennai, Tamil Nadu, India', 'IT Delivery Campus', 'Solar-integrated campus with rainwater harvesting', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000003', '11111111-1111-4111-8111-000000000002', 'Jamnagar Refining & Petrochemical Complex', 'Jamnagar, Gujarat, India', 'Refinery & Petrochemicals', '1.4 million barrels/day refining capacity', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000004', '11111111-1111-4111-8111-000000000003', 'Infosys Electronic City Campus', 'Bengaluru, Karnataka, India', 'Corporate & IT Campus', 'LEED Platinum certified campus with smart microgrid', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000005', '11111111-1111-4111-8111-000000000004', 'HDFC Bank House Corporate HQ', 'Mumbai, Maharashtra, India', 'Corporate Headquarters', '8,700+ branches nationwide under operational boundary', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000006', '11111111-1111-4111-8111-000000000005', 'ITC Bhadrachalam Paperboards Unit', 'Bhadrachalam, Telangana, India', 'Manufacturing Plant', 'Biomass-powered integrated pulp and paperboard mill', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000007', '11111111-1111-4111-8111-000000000006', 'Mahindra Chakan Automotive Plant', 'Pune, Maharashtra, India', 'Automotive Assembly Plant', 'EV & SUV manufacturing with Zero Liquid Discharge', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000008', '11111111-1111-4111-8111-000000000007', 'L&T Hazira Manufacturing Complex', 'Surat, Gujarat, India', 'Heavy Engineering Facility', 'Green electrolyzer and heavy modular fabrication', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000009', '11111111-1111-4111-8111-000000000008', 'Wipro Sarjapur Corporate Campus', 'Bengaluru, Karnataka, India', 'Corporate & IT Campus', '80%+ renewable power procurement campus', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000010', '11111111-1111-4111-8111-000000000009', 'Nxtra by Airtel Hyperscale Data Center', 'Chennai, Tamil Nadu, India', 'Data Center', '38 MW green-power-backed hyperscale facility', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6)),
  ('22222222-2222-4222-8222-000000000011', '11111111-1111-4111-8111-000000000010', 'Khavda Renewable Energy Park', 'Kutch, Gujarat, India', 'Solar & Wind Power Plant', '30 GW planned hybrid renewable energy generation park', 'Operational Control', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6));
