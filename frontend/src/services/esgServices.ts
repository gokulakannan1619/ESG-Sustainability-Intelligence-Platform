import { apiClient } from './apiClient';
import type {
  AgentDefinition,
  AuditLineageRecord,
  CalculationRecord,
  Company,
  ComplianceRequirementResult,
  ConflictRecord,
  CsvDataset,
  CsvDatasetPage,
  DashboardSummary,
  EmissionFactor,
  ESGDocument,
  ESGReportRecord,
  EvidenceRecord,
  ExecutionLogEntry,
  ExtractedMetric,
  Facility,
  GroundTruthAnswer,
  GroundTruthMetric,
  PaginatedResponse,
  QuestionAnswerItem,
  Questionnaire,
  QualityEvaluationResult,
  UserAccount,
  WebResearchResult,
  WorkflowRun,
} from '@/types/esg';

export const dashboardService = {
  getSummary: async (companyId: string, year: number): Promise<DashboardSummary> => {
    const { data } = await apiClient.get<DashboardSummary>('/dashboard/summary', {
      params: { company_id: companyId, year },
    });
    return data;
  },
};

export const qualityService = {
  evaluate: async (payload: {
    company_id: string;
    reporting_year: number;
    expected_metrics: GroundTruthMetric[];
    expected_answers: GroundTruthAnswer[];
  }): Promise<QualityEvaluationResult> => {
    const { data } = await apiClient.post<QualityEvaluationResult>(
      '/evaluations/ground-truth',
      payload
    );
    return data;
  },
};

export const datasetsService = {
  list: async (): Promise<CsvDataset[]> => {
    const { data } = await apiClient.get<CsvDataset[]>('/datasets');
    return data;
  },
  getRows: async (
    datasetId: string,
    params: { page: number; page_size: number; search?: string }
  ): Promise<CsvDatasetPage> => {
    const { data } = await apiClient.get<CsvDatasetPage>(
      `/datasets/${encodeURIComponent(datasetId)}/rows`,
      { params }
    );
    return data;
  },
};

export const companiesService = {
  list: async (): Promise<Company[]> => {
    const { data } = await apiClient.get<Company[]>('/companies');
    return data;
  },
  create: async (payload: Omit<Company, 'id' | 'created_at'>): Promise<Company> => {
    const { data } = await apiClient.post<Company>('/companies', payload);
    return data;
  },
  update: async (
    id: string,
    payload: Partial<Omit<Company, 'id' | 'created_at'>>
  ): Promise<Company> => {
    const { data } = await apiClient.put<Company>(`/companies/${id}`, payload);
    return data;
  },
};

export const facilitiesService = {
  list: async (companyId?: string): Promise<Facility[]> => {
    const { data } = await apiClient.get<Facility[]>('/facilities', {
      params: companyId ? { company_id: companyId } : undefined,
    });
    return data;
  },
  create: async (payload: Omit<Facility, 'id'>): Promise<Facility> => {
    const { data } = await apiClient.post<Facility>('/facilities', payload);
    return data;
  },
};

export const documentsService = {
  list: async (companyId?: string, status?: string): Promise<ESGDocument[]> => {
    const { data } = await apiClient.get<ESGDocument[]>('/documents', {
      params: { company_id: companyId, status: status || undefined },
    });
    return data;
  },
  upload: async (formData: FormData): Promise<ESGDocument> => {
    const { data } = await apiClient.post<ESGDocument>('/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  retry: async (documentId: string): Promise<ESGDocument> => {
    const { data } = await apiClient.post<ESGDocument>(`/documents/${documentId}/retry`);
    return data;
  },
  getExtractedMetrics: async (documentId: string): Promise<ExtractedMetric[]> => {
    const { data } = await apiClient.get<ExtractedMetric[]>(`/documents/${documentId}/metrics`);
    return data;
  },
};

export const questionnairesService = {
  list: async (companyId?: string): Promise<Questionnaire[]> => {
    const { data } = await apiClient.get<Questionnaire[]>('/questionnaires', {
      params: companyId ? { company_id: companyId } : undefined,
    });
    return data;
  },
  create: async (payload: {
    company_id: string;
    title: string;
    reporting_year: number;
  }): Promise<Questionnaire> => {
    const { data } = await apiClient.post<Questionnaire>('/questionnaires', payload);
    return data;
  },
  importFile: async (formData: FormData): Promise<Questionnaire> => {
    const { data } = await apiClient.post<Questionnaire>('/questionnaires/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  autoFill: async (questionnaireId: string): Promise<{ workflow_id: string }> => {
    const { data } = await apiClient.post<{ workflow_id: string }>(
      `/questionnaires/${questionnaireId}/auto-fill`
    );
    return data;
  },
  listQuestions: async (
    questionnaireId: string,
    page = 1,
    pageSize = 25
  ): Promise<PaginatedResponse<QuestionAnswerItem>> => {
    const { data } = await apiClient.get<PaginatedResponse<QuestionAnswerItem>>(
      `/questionnaires/${questionnaireId}/questions`,
      { params: { page, page_size: pageSize } }
    );
    return data;
  },
  approveAnswer: async (answerId: string): Promise<QuestionAnswerItem> => {
    const { data } = await apiClient.post<QuestionAnswerItem>(`/answers/${answerId}/approve`);
    return data;
  },
  rejectAnswer: async (answerId: string, reason: string): Promise<QuestionAnswerItem> => {
    const { data } = await apiClient.post<QuestionAnswerItem>(`/answers/${answerId}/reject`, {
      reason,
    });
    return data;
  },
  updateAnswer: async (answerId: string, answerText: string): Promise<QuestionAnswerItem> => {
    const { data } = await apiClient.put<QuestionAnswerItem>(`/answers/${answerId}`, {
      answer_text: answerText,
    });
    return data;
  },
  reevaluateAnswer: async (answerId: string): Promise<{ workflow_id: string }> => {
    const { data } = await apiClient.post<{ workflow_id: string }>(
      `/answers/${answerId}/reevaluate`
    );
    return data;
  },
};

export const metricsEvidenceService = {
  listMetrics: async (params: {
    company_id?: string;
    category?: string;
    year?: number;
  }): Promise<ExtractedMetric[]> => {
    const { data } = await apiClient.get<ExtractedMetric[]>('/metrics', { params });
    return data;
  },
  searchEvidence: async (params: {
    query?: string;
    company_id?: string;
    year?: number;
    source_type?: string;
  }): Promise<EvidenceRecord[]> => {
    const { data } = await apiClient.get<EvidenceRecord[]>('/evidence/search', { params });
    return data;
  },
};

export const webResearchService = {
  scrapePublicSources: async (payload: {
    company_id: string;
    reporting_year: number;
    urls: string[];
    max_pages?: number;
  }): Promise<WebResearchResult> => {
    const { data } = await apiClient.post<WebResearchResult>('/web-research/scrape', payload);
    return data;
  },
};

export const calculationsService = {
  listFactors: async (): Promise<EmissionFactor[]> => {
    const { data } = await apiClient.get<EmissionFactor[]>('/calculations/emission-factors');
    return data;
  },
  listHistory: async (companyId?: string): Promise<CalculationRecord[]> => {
    const { data } = await apiClient.get<CalculationRecord[]>('/calculations', {
      params: companyId ? { company_id: companyId } : undefined,
    });
    return data;
  },
  runCalculation: async (payload: {
    company_id: string;
    facility_id?: string;
    scope: CalculationRecord['scope'];
    category: string;
    activity_data: number;
    activity_unit: string;
    emission_factor_id: string;
    reporting_year: number;
  }): Promise<CalculationRecord> => {
    const { data } = await apiClient.post<CalculationRecord>('/calculations/run', payload);
    return data;
  },
};

export const complianceConflictsService = {
  listCompliance: async (
    companyId: string,
    framework?: string
  ): Promise<ComplianceRequirementResult[]> => {
    const { data } = await apiClient.get<ComplianceRequirementResult[]>('/compliance', {
      params: { company_id: companyId, framework: framework || undefined },
    });
    return data;
  },
  updateAssessment: async (
    resultId: string,
    payload: { applicable: boolean; material: boolean; rationale: string }
  ): Promise<ComplianceRequirementResult> => {
    const { data } = await apiClient.put<ComplianceRequirementResult>(
      `/compliance/${resultId}/assessment`,
      payload
    );
    return data;
  },
  listConflicts: async (companyId?: string): Promise<ConflictRecord[]> => {
    const { data } = await apiClient.get<ConflictRecord[]>('/conflicts', {
      params: companyId ? { company_id: companyId } : undefined,
    });
    return data;
  },
  resolveConflict: async (
    conflictId: string,
    payload: {
      action: 'Investigate' | 'Request Evidence' | 'Escalate' | 'Resolve';
      explanation: string;
    }
  ): Promise<ConflictRecord> => {
    const { data } = await apiClient.post<ConflictRecord>(
      `/conflicts/${conflictId}/resolve`,
      payload
    );
    return data;
  },
};

export const aiOperationsService = {
  listAgents: async (): Promise<AgentDefinition[]> => {
    const { data } = await apiClient.get<AgentDefinition[]>('/agents');
    return data;
  },
  runAgent: async (agentId: string, objective: string): Promise<{ workflow_id: string }> => {
    const { data } = await apiClient.post<{ workflow_id: string }>(`/agents/${agentId}/run`, {
      objective,
    });
    return data;
  },
  listWorkflows: async (companyId?: string): Promise<WorkflowRun[]> => {
    const { data } = await apiClient.get<WorkflowRun[]>('/workflows', {
      params: companyId ? { company_id: companyId } : undefined,
    });
    return data;
  },
  resumeWorkflow: async (workflowId: string): Promise<WorkflowRun> => {
    const { data } = await apiClient.post<WorkflowRun>(`/workflows/${workflowId}/resume`);
    return data;
  },
  startWorkflow: async (payload: {
    company_id: string;
    objective: string;
    reporting_year: number;
    source_urls: string[];
    report_format: 'PDF' | 'Excel';
  }): Promise<WorkflowRun> => {
    const { data } = await apiClient.post<WorkflowRun>('/workflows/start', {
      ...payload,
      async: true,
    });
    return data;
  },
  listLogs: async (params: {
    level?: string;
    agent_name?: string;
    workflow_id?: string;
  }): Promise<ExecutionLogEntry[]> => {
    const { data } = await apiClient.get<ExecutionLogEntry[]>('/logs', { params });
    return data;
  },
};

export const reportingAdminService = {
  listReports: async (companyId?: string): Promise<ESGReportRecord[]> => {
    const { data } = await apiClient.get<ESGReportRecord[]>('/reports', {
      params: companyId ? { company_id: companyId } : undefined,
    });
    return data;
  },
  generateReport: async (payload: {
    company_id: string;
    reporting_year: number;
    format: 'PDF' | 'Excel';
  }): Promise<ESGReportRecord> => {
    const { data } = await apiClient.post<ESGReportRecord>('/reports/generate', payload);
    return data;
  },
  listAuditHistory: async (companyId?: string): Promise<AuditLineageRecord[]> => {
    const { data } = await apiClient.get<AuditLineageRecord[]>('/audit', {
      params: companyId ? { company_id: companyId } : undefined,
    });
    return data;
  },
  listUsers: async (): Promise<UserAccount[]> => {
    const { data } = await apiClient.get<UserAccount[]>('/users');
    return data;
  },
  saveSettings: async (payload: Record<string, unknown>): Promise<{ status: string }> => {
    const { data } = await apiClient.put<{ status: string }>('/settings', payload);
    return data;
  },
};
