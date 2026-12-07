export type ESGCategory = 'Environmental' | 'Social' | 'Governance';

export type DocumentType = 'pdf_digital' | 'pdf_scanned' | 'excel' | 'word' | 'image';
export type DocumentStatus = 'uploaded' | 'queued' | 'processing' | 'processed' | 'failed';

export type QuestionStatus =
  | 'Not Started'
  | 'Processing'
  | 'Answered'
  | 'Partially Answered'
  | 'Not Found'
  | 'Conflict Detected'
  | 'Pending Review'
  | 'Verified'
  | 'Approved'
  | 'Rejected';

export type ComplianceStatus =
  | 'Disclosed'
  | 'Partially Disclosed'
  | 'Missing Information'
  | 'Not Applicable'
  | 'Not Material'
  | 'Requires Review'
  | 'Potential Non-Compliance';

export type UserRoleName = 'Administrator' | 'Sustainability Manager' | 'Reviewer' | 'Viewer';

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface CsvDataset {
  id: string;
  filename: string;
  row_count: number;
  columns: string[];
  size_bytes: number;
  modified_at: string;
}

export interface CsvDatasetPage {
  dataset_id: string;
  columns: string[];
  items: Array<Record<string, string>>;
  page: number;
  page_size: number;
  total: number;
  modified_at: string;
}

export interface Company {
  id: string;
  name: string;
  industry: string;
  location: string;
  reporting_period: string;
  frameworks: string[];
  description?: string;
  created_at: string;
}

export interface Facility {
  id: string;
  company_id: string;
  name: string;
  location: string;
  facility_type: string;
  production_info: string;
  reporting_boundary: string;
  energy_mwh: number | null;
  water_m3: number | null;
  emissions_tco2e: number | null;
}

export interface ESGDocument {
  id: string;
  company_id: string;
  facility_id?: string | null;
  filename: string;
  document_type: DocumentType;
  file_size_bytes: number;
  reporting_year: number;
  status: DocumentStatus;
  progress_pct: number;
  error_message?: string | null;
  uploaded_at: string;
}

export interface ExtractedMetric {
  id: string;
  document_id: string;
  document_name: string;
  company_id: string;
  facility_name?: string;
  category: ESGCategory;
  metric_name: string;
  original_value: string;
  normalized_value: number;
  original_unit: string;
  normalized_unit: string;
  reporting_year: number;
  page_number?: number | null;
  paragraph_ref?: string | null;
  excel_sheet?: string | null;
  cell_ref?: string | null;
  extraction_method: string;
  confidence: number | null;
}

export interface EvidenceRecord {
  id: string;
  company_id?: string;
  company_name?: string;
  document_id: string;
  document_name: string;
  source_type: 'document' | 'web' | 'calculation';
  excerpt: string;
  page_number?: number | null;
  paragraph_ref?: string | null;
  excel_sheet?: string | null;
  cell_ref?: string | null;
  source_url?: string | null;
  reporting_year: number;
  facility_name?: string | null;
  is_primary: boolean;
  duplicate_of_id?: string | null;
  relevance_score?: number | null;
}

export interface WebResearchResult {
  company_id: string;
  reporting_year: number;
  rendering_mode: 'static_html';
  sources: Array<{
    url: string;
    retrieved_at: string;
    text_blocks: string[];
    blocks_found: number;
    blocks_truncated: boolean;
    new_evidence_count: number;
  }>;
  stored_evidence_count: number;
  duplicate_evidence_count: number;
}

export interface Questionnaire {
  id: string;
  company_id: string;
  title: string;
  reporting_year: number;
  source_filename?: string | null;
  total_questions: number;
  answered_questions: number;
  status: string;
  created_at: string;
}

export interface QuestionAnswerItem {
  id: string;
  questionnaire_id: string;
  question_code: string;
  question_text: string;
  category: ESGCategory;
  mapped_metric?: string | null;
  answer_text: string;
  status: QuestionStatus;
  reporting_period: string;
  confidence: number | null;
  verification_status: string;
  reviewer_status: string;
  rejection_reason?: string | null;
  evidence: EvidenceRecord[];
  calculation_id?: string | null;
  has_conflict: boolean;
}

export interface EmissionFactor {
  id: string;
  name: string;
  scope: 'Scope 1' | 'Scope 2' | 'Scope 3';
  category: string;
  factor_value: number;
  factor_unit: string;
  activity_unit: string;
  geography: string;
  source: string;
  version: string;
  effective_from: string;
  effective_to?: string | null;
}

export interface CalculationRecord {
  id: string;
  company_id: string;
  facility_id?: string | null;
  scope: 'Scope 1' | 'Scope 2 Location-Based' | 'Scope 2 Market-Based' | 'Scope 3';
  category: string;
  activity_data: number;
  activity_unit: string;
  emission_factor_id: string;
  emission_factor_value: number;
  factor_source: string;
  factor_version: string;
  reporting_year: number;
  result_tco2e: number;
  result_unit: 'tCO2e';
  created_at: string;
}

export interface ComplianceRequirementResult {
  id: string;
  framework: 'BRSR' | 'GRI' | 'IFRS S1' | 'IFRS S2' | 'ESRS' | 'GHG Protocol';
  framework_version: string;
  requirement_id: string;
  description: string;
  applicable: boolean;
  material: boolean;
  status: ComplianceStatus;
  evidence_count: number;
  assessment_notes: string;
  last_reviewed_at?: string | null;
}

export interface ConflictSide {
  evidence_id: string;
  value: string;
  unit: string;
  reporting_year: number;
  facility_name: string;
  boundary: string;
  data_quality: 'Actual' | 'Estimated';
  source_name: string;
  reference: string;
}

export interface ConflictRecord {
  id: string;
  company_id: string;
  metric_name: string;
  status: 'Open' | 'Investigating' | 'Escalated' | 'Resolved';
  difference_summary: string;
  reason: string;
  left_source: ConflictSide;
  right_source: ConflictSide;
  reviewer_decision?: string | null;
  resolution_explanation?: string | null;
  resolved_at?: string | null;
}

export interface AgentDefinition {
  id: string;
  name: string;
  responsibility: string;
  registration_status: 'Registered' | 'Disabled';
  last_execution_at: string | null;
  successful_executions: number;
  failed_executions: number;
  avg_duration_ms: number | null;
  tools: string[];
  input_schema: Record<string, string>;
  output_schema: Record<string, string>;
}

export interface WorkflowCheckpoint {
  id: string;
  step_name: string;
  status: 'completed' | 'failed' | 'pending';
  created_at: string;
  duration_ms?: number | null;
  tokens_used?: number | null;
  retry_number?: number;
}

export interface WorkflowRun {
  id: string;
  company_id: string;
  company_name: string;
  objective: string;
  source_urls?: string[];
  status: 'queued' | 'running' | 'completed' | 'failed' | 'paused';
  agent_sequence: string[];
  started_at: string;
  ended_at?: string | null;
  duration_ms?: number | null;
  token_usage?: number | null;
  tool_calls: number;
  retry_count: number;
  error_message?: string | null;
  measurable_cost_usd?: number | null;
  can_resume: boolean;
  checkpoints: WorkflowCheckpoint[];
}

export interface ExecutionLogEntry {
  id: string;
  timestamp: string;
  level: 'INFO' | 'WARNING' | 'ERROR';
  log_type: 'agent' | 'workflow' | 'tool' | 'error';
  workflow_id: string;
  agent_name: string;
  tool_name?: string | null;
  message: string;
  duration_ms?: number | null;
}

export interface ESGReportRecord {
  id: string;
  company_id: string;
  title: string;
  format: 'PDF' | 'Excel';
  reporting_year: number;
  version: string;
  generated_at: string;
  status: 'Ready' | 'Generating' | 'Failed';
  download_url: string;
}

export interface AuditLineageRecord {
  id: string;
  question_id: string;
  question_text: string;
  workflow_id: string;
  agent_task: string;
  source_document: string;
  evidence_ref: string;
  extracted_metric: string;
  calculation_ref?: string | null;
  verification_status: string;
  approval_status: string;
  reviewer_name?: string | null;
  final_answer_summary: string;
  updated_at: string;
  approval_history: Array<{
    decision: string;
    reason: string | null;
    reviewer_name: string | null;
    created_at: string;
  }>;
}

export interface UserAccount {
  id: string;
  full_name: string;
  email: string;
  role: UserRoleName;
  company_access: string[];
  active: boolean;
  last_login_at?: string | null;
}

export interface DashboardSummary {
  total_companies: number;
  total_facilities: number;
  uploaded_documents: number;
  processed_documents: number;
  total_questions: number;
  answered_questions: number;
  extraction_accuracy_pct: number | null;
  autofill_accuracy_pct: number | null;
  evidence_coverage_pct: number | null;
  web_evidence_count: number;
  web_source_count: number;
  web_evidence_last_saved_at: string | null;
  total_emissions_tco2e: number | null;
  open_conflicts: number;
  scope_breakdown: Array<{ scope: string; tco2e: number }>;
  monthly_emissions: Array<{ month: string; scope1: number; scope2: number; scope3: number }>;
  resource_trends: Array<{
    month: string;
    energy_mwh: number;
    water_m3: number;
    waste_tons: number;
  }>;
  esg_distribution: Array<{ category: string; count: number }>;
  compliance_distribution: Array<{ status: string; count: number }>;
  agent_activity: Array<{ agent: string; runs: number; errors: number }>;
  recent_uploads: ESGDocument[];
  pending_approvals: QuestionAnswerItem[];
  recent_workflows: WorkflowRun[];
  unresolved_conflicts: ConflictRecord[];
}

export interface GroundTruthMetric {
  metric_name: string;
  normalized_value: number;
  normalized_unit: string;
}

export interface GroundTruthAnswer {
  question_id: string;
  answer: string;
}

export interface QualityEvaluationResult {
  id: string;
  company_id: string;
  reporting_year: number;
  extraction_accuracy_pct: number | null;
  autofill_accuracy_pct: number | null;
  evidence_coverage_pct: number | null;
  validation_pass_rate_pct: number | null;
  expected_metrics: number;
  expected_answers: number;
  details: {
    metrics: Array<{
      metric_name: string;
      matched: boolean;
      evidence_linked: boolean;
      open_conflict: boolean;
    }>;
    answers: Array<{
      question_id: string;
      matched: boolean;
      evidence_linked: boolean;
    }>;
  };
  evaluated_at: string;
}
