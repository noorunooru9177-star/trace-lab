import type {
  AnalyzeNotesResponse,
  ChatResponse,
  CompareExperimentsResponse,
  Experiment,
  ExperimentSummary,
  FlashcardItem,
  FollowUpResponse,
  GapAnalysisResult,
  HealthResponse,
  LabScanResponse,
  LanguageConfig,
  MemorySearchResponse,
  QuizQuestion,
  ReportGeneratedResponse,
  ReportOut,
  ReproducibilityEvaluation,
  StudyDoubt,
  StudyQuestionItem,
  StudyRecord,
  StudyRecordSummary,
} from './types';

async function parseError(res: Response): Promise<never> {
  let message = `Request failed (${res.status})`;
  try {
    const errBody = await res.json();
    if (typeof errBody?.detail === 'string') {
      message = errBody.detail;
    } else if (Array.isArray(errBody?.detail)) {
      message = errBody.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join('; ');
    } else if (errBody?.error) {
      message = `${errBody.error}: ${errBody.detail || ''}`;
    }
  } catch {
    // ignore parse failure
  }
  throw new Error(message);
}

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) return parseError(res);
  return res.json() as Promise<T>;
}

async function requestForm<T>(url: string, formData: FormData): Promise<T> {
  const res = await fetch(url, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) return parseError(res);
  return res.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<HealthResponse>('/api/health'),

  // --- Lab Intelligence ---
  listExperiments: () => requestJson<ExperimentSummary[]>('/api/experiments'),
  getExperiment: (id: number) => requestJson<Experiment>(`/api/experiments/${id}`),
  deleteExperiment: (id: number) =>
    requestJson<{ deleted: boolean; experiment_id: number }>(`/api/experiments/${id}`, {
      method: 'DELETE',
    }),
  analyzeNotes: (payload: {
    notes: string;
    session_id?: string;
    experiment_id?: number;
    title_hint?: string;
  }) =>
    requestJson<AnalyzeNotesResponse>('/api/ai/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitFollowUp: (payload: {
    experiment_id: number;
    answer: string;
    question_id?: number;
    session_id?: string;
  }) =>
    requestJson<FollowUpResponse>('/api/ai/follow-up', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  scanLabNotes: (payload: {
    file?: File | null;
    notes?: string;
    language: LanguageConfig;
    createExperiment: boolean;
  }) => {
    const fd = new FormData();
    if (payload.file) fd.append('file', payload.file);
    fd.append('notes', payload.notes || '');
    fd.append('language_json', JSON.stringify(payload.language));
    fd.append('create_experiment', String(payload.createExperiment));
    return requestForm<LabScanResponse>('/api/lab/scan', fd);
  },
  chat: (payload: { message: string; session_id: string; experiment_id?: number | null }) =>
    requestJson<ChatResponse>('/api/ai/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  searchMemory: (query: string, limit = 10) =>
    requestJson<MemorySearchResponse>('/api/memory/search', {
      method: 'POST',
      body: JSON.stringify({ query, limit }),
    }),
  detectGaps: (experimentId: number) =>
    requestJson<GapAnalysisResult>(`/api/analysis/gaps/${experimentId}`, { method: 'POST' }),
  evaluateReproducibility: (experimentId: number) =>
    requestJson<ReproducibilityEvaluation>(`/api/analysis/reproducibility/${experimentId}`, {
      method: 'POST',
    }),
  compareExperiments: (experimentIdA: number, experimentIdB: number) =>
    requestJson<CompareExperimentsResponse>('/api/analysis/compare', {
      method: 'POST',
      body: JSON.stringify({ experiment_id_a: experimentIdA, experiment_id_b: experimentIdB }),
    }),
  generateReport: (experimentId: number, reportType: 'pdf' | 'json' = 'pdf') =>
    requestJson<ReportGeneratedResponse>(`/api/reports/${experimentId}`, {
      method: 'POST',
      body: JSON.stringify({ report_type: reportType }),
    }),
  listExperimentReports: (experimentId: number) =>
    requestJson<ReportOut[]>(`/api/reports/experiment/${experimentId}`),

  // --- Universal Study Assistant & Tools ---
  processStudyMaterial: (payload: {
    file?: File | null;
    notes?: string;
    titleHint?: string;
    language: LanguageConfig;
  }) => {
    const fd = new FormData();
    if (payload.file) fd.append('file', payload.file);
    fd.append('notes', payload.notes || '');
    fd.append('title_hint', payload.titleHint || '');
    fd.append('language_json', JSON.stringify(payload.language));
    return requestForm<StudyRecord>('/api/study/process', fd);
  },
  listStudyRecords: () => requestJson<StudyRecordSummary[]>('/api/study'),
  getStudyRecord: (id: number) => requestJson<StudyRecord>(`/api/study/${id}`),
  updateStudyRecord: (
    id: number,
    payload: {
      title?: string;
      final_corrected_notes?: string;
      detected_questions?: StudyQuestionItem[];
    },
  ) =>
    requestJson<StudyRecord>(`/api/study/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteStudyRecord: (id: number) =>
    requestJson<{ deleted: boolean; study_id: number }>(`/api/study/${id}`, { method: 'DELETE' }),
  exportStudyPdf: (id: number) =>
    requestJson<{ filename: string; download_url: string }>(`/api/study/${id}/export-pdf`, {
      method: 'POST',
    }),

  smartExplain: (payload: {
    topic_or_concept: string;
    subject?: string;
    study_record_id?: number | null;
    language: LanguageConfig;
  }) =>
    requestJson<{
      simple_explanation: string;
      key_intuition: string;
      formulas_or_rules: string[];
      worked_example: string;
      common_pitfalls: string[];
    }>('/api/study/tools/explain', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateNotes: (payload: {
    study_record_id?: number | null;
    content?: string;
    subject?: string;
    language: LanguageConfig;
  }) =>
    requestJson<{
      short_notes: string[];
      detailed_notes: string;
      chapter_summary: string;
      key_terms: Array<{ term: string; definition: string }>;
    }>('/api/study/tools/notes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateImportantQuestions: (payload: {
    study_record_id?: number | null;
    content?: string;
    count?: number;
    language: LanguageConfig;
  }) =>
    requestJson<{
      questions: Array<{ question: string; difficulty: string; answer: string; key_concept: string }>;
    }>('/api/study/tools/important-questions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateQuiz: (payload: {
    study_record_id?: number | null;
    content?: string;
    count?: number;
    difficulty?: 'easy' | 'medium' | 'hard';
    language: LanguageConfig;
  }) =>
    requestJson<{ quiz: QuizQuestion[] }>('/api/study/tools/quiz', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateFlashcards: (payload: {
    study_record_id?: number | null;
    content?: string;
    count?: number;
    language: LanguageConfig;
  }) =>
    requestJson<{ flashcards: FlashcardItem[] }>('/api/study/tools/flashcards', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  verifyAnswer: (payload: {
    question: string;
    student_answer: string;
    subject?: string;
    language: LanguageConfig;
  }) =>
    requestJson<{
      status: string;
      is_correct: boolean | null;
      mistakes: string[];
      explanation: string;
      corrected_answer: string;
      step_by_step_solution: string[];
    }>('/api/study/tools/verify-answer', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  evaluatePractice: (payload: {
    question: string;
    student_attempt: string;
    subject?: string;
    study_record_id?: number | null;
    language: LanguageConfig;
  }) =>
    requestJson<StudyDoubt>('/api/study/tools/practice', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  solveDoubt: (payload: {
    question: string;
    study_record_id?: number | null;
    file?: File | null;
    language: LanguageConfig;
  }) => {
    const fd = new FormData();
    fd.append('question', payload.question);
    if (payload.study_record_id) fd.append('study_record_id', String(payload.study_record_id));
    fd.append('language_json', JSON.stringify(payload.language));
    if (payload.file) fd.append('file', payload.file);
    return requestForm<StudyDoubt>('/api/study/tools/doubt', fd);
  },

  askPdf: (payload: {
    question: string;
    study_record_id?: number | null;
    file?: File | null;
    language: LanguageConfig;
  }) => {
    const fd = new FormData();
    fd.append('question', payload.question);
    if (payload.study_record_id) fd.append('study_record_id', String(payload.study_record_id));
    fd.append('language_json', JSON.stringify(payload.language));
    if (payload.file) fd.append('file', payload.file);
    return requestForm<StudyDoubt>('/api/study/pdf/ask', fd);
  },
};
