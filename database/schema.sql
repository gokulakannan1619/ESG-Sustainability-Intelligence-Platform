-- ==============================================================================
-- ESG Intelligence AI - MySQL 8 Database Schema (25 Normalized Tables)
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS esg_intelligence_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE esg_intelligence_db;

CREATE TABLE IF NOT EXISTS users (
  id VARCHAR(36) PRIMARY KEY,
  full_name VARCHAR(150) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  last_login_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS roles (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(64) NOT NULL UNIQUE,
  description VARCHAR(255) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS companies (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(200) NOT NULL,
  industry VARCHAR(120) NOT NULL,
  location VARCHAR(200) NOT NULL,
  reporting_period VARCHAR(50) NOT NULL,
  frameworks_json JSON NOT NULL,
  description TEXT NULL,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_companies_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_roles (
  id VARCHAR(36) PRIMARY KEY,
  user_id VARCHAR(36) NOT NULL,
  role_id VARCHAR(36) NOT NULL,
  company_id VARCHAR(36) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_user_role_company (user_id, role_id, company_id),
  INDEX ix_user_roles_user_company (user_id, company_id),
  CONSTRAINT fk_ur_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_ur_role FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
  CONSTRAINT fk_ur_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS facilities (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  name VARCHAR(200) NOT NULL,
  location VARCHAR(200) NOT NULL,
  facility_type VARCHAR(100) NOT NULL,
  production_info TEXT NULL,
  reporting_boundary VARCHAR(120) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_facilities_company (company_id),
  CONSTRAINT fk_fac_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS documents (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  facility_id VARCHAR(36) NULL,
  filename VARCHAR(255) NOT NULL,
  safe_filename VARCHAR(255) NOT NULL,
  storage_path VARCHAR(512) NOT NULL,
  mime_type VARCHAR(120) NOT NULL,
  document_type VARCHAR(40) NOT NULL,
  file_size_bytes INT NOT NULL,
  sha256_hash VARCHAR(64) NOT NULL,
  reporting_year INT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'uploaded',
  progress_pct INT NOT NULL DEFAULT 0,
  error_message TEXT NULL,
  metadata_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_documents_company_year (company_id, reporting_year),
  INDEX ix_documents_status (status),
  INDEX ix_documents_sha256 (sha256_hash),
  CONSTRAINT fk_doc_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
  CONSTRAINT fk_doc_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS document_chunks (
  id VARCHAR(36) PRIMARY KEY,
  document_id VARCHAR(36) NOT NULL,
  chunk_index INT NOT NULL,
  content LONGTEXT NOT NULL,
  content_hash VARCHAR(64) NOT NULL,
  chroma_id VARCHAR(128) NULL,
  page_number INT NULL,
  paragraph_ref VARCHAR(120) NULL,
  excel_sheet VARCHAR(120) NULL,
  cell_ref VARCHAR(64) NULL,
  metadata_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_chunks_doc_index (document_id, chunk_index),
  INDEX ix_chunks_chroma (chroma_id),
  CONSTRAINT fk_chunk_doc FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS extracted_metrics (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  facility_id VARCHAR(36) NULL,
  document_id VARCHAR(36) NOT NULL,
  category VARCHAR(32) NOT NULL,
  metric_name VARCHAR(200) NOT NULL,
  original_value VARCHAR(120) NOT NULL,
  normalized_value DOUBLE NOT NULL,
  original_unit VARCHAR(64) NOT NULL,
  normalized_unit VARCHAR(64) NOT NULL,
  reporting_year INT NOT NULL,
  page_number INT NULL,
  paragraph_ref VARCHAR(120) NULL,
  excel_sheet VARCHAR(120) NULL,
  cell_ref VARCHAR(64) NULL,
  extraction_method VARCHAR(64) NOT NULL,
  confidence DOUBLE NULL,
  data_quality VARCHAR(32) NOT NULL DEFAULT 'Actual',
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_metrics_company_cat_year (company_id, category, reporting_year),
  CONSTRAINT fk_met_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
  CONSTRAINT fk_met_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL,
  CONSTRAINT fk_met_doc FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS evidence (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  facility_id VARCHAR(36) NULL,
  document_id VARCHAR(36) NULL,
  chunk_id VARCHAR(36) NULL,
  source_type VARCHAR(32) NOT NULL,
  excerpt TEXT NOT NULL,
  source_url VARCHAR(512) NULL,
  page_number INT NULL,
  paragraph_ref VARCHAR(120) NULL,
  excel_sheet VARCHAR(120) NULL,
  cell_ref VARCHAR(64) NULL,
  reporting_year INT NOT NULL,
  is_primary BOOLEAN NOT NULL DEFAULT TRUE,
  duplicate_of_id VARCHAR(36) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_evidence_company_year (company_id, reporting_year),
  CONSTRAINT fk_ev_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
  CONSTRAINT fk_ev_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL,
  CONSTRAINT fk_ev_doc FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE SET NULL,
  CONSTRAINT fk_ev_chunk FOREIGN KEY (chunk_id) REFERENCES document_chunks(id) ON DELETE SET NULL,
  CONSTRAINT fk_ev_dup FOREIGN KEY (duplicate_of_id) REFERENCES evidence(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS questionnaires (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  title VARCHAR(255) NOT NULL,
  reporting_year INT NOT NULL,
  source_filename VARCHAR(255) NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'draft',
  total_questions INT NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_questionnaires_company_year (company_id, reporting_year),
  CONSTRAINT fk_qn_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS questions (
  id VARCHAR(36) PRIMARY KEY,
  questionnaire_id VARCHAR(36) NOT NULL,
  question_code VARCHAR(64) NOT NULL,
  question_text TEXT NOT NULL,
  category VARCHAR(32) NOT NULL DEFAULT 'Environmental',
  mapped_metric VARCHAR(200) NULL,
  semantic_tags_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_questions_questionnaire (questionnaire_id),
  CONSTRAINT fk_q_qn FOREIGN KEY (questionnaire_id) REFERENCES questionnaires(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS answers (
  id VARCHAR(36) PRIMARY KEY,
  question_id VARCHAR(36) NOT NULL,
  answer_text TEXT NOT NULL,
  status VARCHAR(40) NOT NULL DEFAULT 'Not Started',
  reporting_period VARCHAR(50) NOT NULL,
  evidence_ids_json JSON NOT NULL,
  source_refs_json JSON NOT NULL,
  confidence DOUBLE NULL,
  verification_status VARCHAR(40) NOT NULL DEFAULT 'Pending',
  reviewer_status VARCHAR(40) NOT NULL DEFAULT 'Pending',
  rejection_reason TEXT NULL,
  calculation_id VARCHAR(36) NULL,
  has_conflict BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_answers_question (question_id),
  INDEX ix_answers_status (status),
  CONSTRAINT fk_ans_question FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS agents (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE,
  responsibility TEXT NOT NULL,
  registration_status VARCHAR(32) NOT NULL DEFAULT 'Registered',
  input_schema_json JSON NOT NULL,
  output_schema_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS agent_tools (
  id VARCHAR(36) PRIMARY KEY,
  agent_id VARCHAR(36) NOT NULL,
  tool_name VARCHAR(120) NOT NULL,
  description VARCHAR(255) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_agent_tools_agent (agent_id),
  CONSTRAINT fk_tool_agent FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS workflow_runs (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  objective TEXT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'queued',
  input_payload_json JSON NOT NULL,
  agent_sequence_json JSON NOT NULL,
  checkpoints_json JSON NOT NULL,
  current_checkpoint VARCHAR(120) NULL,
  started_at DATETIME(6) NOT NULL,
  ended_at DATETIME(6) NULL,
  duration_ms INT NULL,
  token_usage INT NULL,
  tool_calls INT NOT NULL DEFAULT 0,
  retry_count INT NOT NULL DEFAULT 0,
  measurable_cost_usd DOUBLE NULL,
  error_message TEXT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_workflows_company (company_id),
  INDEX ix_workflows_status (status),
  CONSTRAINT fk_wf_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS agent_logs (
  id VARCHAR(36) PRIMARY KEY,
  workflow_id VARCHAR(36) NOT NULL,
  agent_name VARCHAR(100) NOT NULL,
  task_id VARCHAR(64) NULL,
  log_type VARCHAR(32) NOT NULL DEFAULT 'agent',
  level VARCHAR(16) NOT NULL DEFAULT 'INFO',
  tool_name VARCHAR(120) NULL,
  message TEXT NOT NULL,
  input_ref VARCHAR(255) NULL,
  output_ref VARCHAR(255) NULL,
  duration_ms INT NULL,
  tokens_used INT NULL,
  retry_number INT NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_agent_logs_workflow (workflow_id),
  INDEX ix_agent_logs_level (level),
  CONSTRAINT fk_log_wf FOREIGN KEY (workflow_id) REFERENCES workflow_runs(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS emission_factors (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(200) NOT NULL,
  scope VARCHAR(32) NOT NULL,
  category VARCHAR(120) NOT NULL,
  factor_value DOUBLE NOT NULL,
  factor_unit VARCHAR(64) NOT NULL,
  activity_unit VARCHAR(64) NOT NULL,
  geography VARCHAR(100) NOT NULL,
  reporting_period VARCHAR(32) NOT NULL,
  source VARCHAR(120) NOT NULL,
  version VARCHAR(64) NOT NULL,
  effective_from DATE NOT NULL,
  effective_to DATE NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_emission_factors_scope (scope, geography)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS calculations (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  facility_id VARCHAR(36) NULL,
  emission_factor_id VARCHAR(36) NOT NULL,
  scope VARCHAR(40) NOT NULL,
  category VARCHAR(120) NOT NULL,
  activity_data DOUBLE NOT NULL,
  activity_unit VARCHAR(64) NOT NULL,
  factor_value_snapshot DOUBLE NOT NULL,
  factor_source VARCHAR(120) NOT NULL,
  factor_version VARCHAR(64) NOT NULL,
  reporting_year INT NOT NULL,
  result_tco2e DOUBLE NOT NULL,
  result_unit VARCHAR(32) NOT NULL DEFAULT 'tCO2e',
  lineage_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_calculations_company_year (company_id, reporting_year),
  CONSTRAINT fk_calc_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
  CONSTRAINT fk_calc_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL,
  CONSTRAINT fk_calc_factor FOREIGN KEY (emission_factor_id) REFERENCES emission_factors(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS compliance_frameworks (
  id VARCHAR(36) PRIMARY KEY,
  code VARCHAR(40) NOT NULL,
  name VARCHAR(150) NOT NULL,
  version VARCHAR(64) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_framework_code_version (code, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS framework_requirements (
  id VARCHAR(36) PRIMARY KEY,
  framework_id VARCHAR(36) NOT NULL,
  requirement_code VARCHAR(64) NOT NULL,
  description TEXT NOT NULL,
  applicability_rule TEXT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_framework_req_code (framework_id, requirement_code),
  CONSTRAINT fk_req_fw FOREIGN KEY (framework_id) REFERENCES compliance_frameworks(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS compliance_results (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  requirement_id VARCHAR(36) NOT NULL,
  reporting_year INT NOT NULL,
  applicable BOOLEAN NOT NULL DEFAULT TRUE,
  material BOOLEAN NOT NULL DEFAULT TRUE,
  status VARCHAR(40) NOT NULL DEFAULT 'Missing Information',
  evidence_ids_json JSON NOT NULL,
  assessment_notes TEXT NOT NULL,
  last_reviewed_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_compliance_results_company_year (company_id, reporting_year),
  CONSTRAINT fk_cr_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
  CONSTRAINT fk_cr_req FOREIGN KEY (requirement_id) REFERENCES framework_requirements(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS conflicts (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  metric_name VARCHAR(200) NOT NULL,
  reporting_year INT NOT NULL,
  left_evidence_id VARCHAR(36) NULL,
  right_evidence_id VARCHAR(36) NULL,
  difference_summary VARCHAR(255) NOT NULL,
  reason TEXT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'Open',
  reviewer_decision VARCHAR(64) NULL,
  resolution_explanation TEXT NULL,
  resolved_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_conflicts_company_status (company_id, status),
  CONSTRAINT fk_conf_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
  CONSTRAINT fk_conf_left FOREIGN KEY (left_evidence_id) REFERENCES evidence(id) ON DELETE SET NULL,
  CONSTRAINT fk_conf_right FOREIGN KEY (right_evidence_id) REFERENCES evidence(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS approvals (
  id VARCHAR(36) PRIMARY KEY,
  answer_id VARCHAR(36) NOT NULL,
  reviewer_id VARCHAR(36) NULL,
  decision VARCHAR(32) NOT NULL,
  reason TEXT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_approvals_answer (answer_id),
  CONSTRAINT fk_app_ans FOREIGN KEY (answer_id) REFERENCES answers(id) ON DELETE CASCADE,
  CONSTRAINT fk_app_rev FOREIGN KEY (reviewer_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS audit_logs (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  question_id VARCHAR(36) NULL,
  workflow_id VARCHAR(36) NULL,
  agent_task VARCHAR(120) NOT NULL,
  source_document VARCHAR(255) NULL,
  evidence_ref VARCHAR(255) NULL,
  extracted_metric VARCHAR(255) NULL,
  calculation_ref VARCHAR(120) NULL,
  verification_status VARCHAR(64) NOT NULL,
  approval_status VARCHAR(64) NOT NULL,
  reviewer_name VARCHAR(150) NULL,
  final_answer_summary TEXT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_audit_logs_company (company_id),
  CONSTRAINT fk_audit_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS reports (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  title VARCHAR(255) NOT NULL,
  report_format VARCHAR(16) NOT NULL,
  reporting_year INT NOT NULL,
  version VARCHAR(32) NOT NULL DEFAULT 'v1.0',
  file_path VARCHAR(512) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'Ready',
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_reports_company_year (company_id, reporting_year),
  CONSTRAINT fk_rep_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS quality_evaluations (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL,
  reporting_year INT NOT NULL,
  extraction_accuracy_pct DOUBLE NULL,
  autofill_accuracy_pct DOUBLE NULL,
  evidence_coverage_pct DOUBLE NULL,
  validation_pass_rate_pct DOUBLE NULL,
  expected_metrics INT NOT NULL DEFAULT 0,
  expected_answers INT NOT NULL DEFAULT 0,
  details_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
