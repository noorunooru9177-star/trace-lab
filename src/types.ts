export interface LanguageConfig {
  input_language: string;
  output_language: string;
  retain_english_terms: boolean;
  translation_mode: boolean;
  writing_style: 'native' | 'transliterated' | 'bilingual';
}

export interface QuantityItem {
  item: string;
  value?: number | string | null;
  unit?: string | null;
  raw_text?: string | null;
  trial?: string | null;
  confirmed?: boolean;
  inferred?: boolean;
  ambiguous?: boolean;
}

export interface MaterialOrEquipmentItem {
  name: string;
  specification?: string | null;
  confirmed?: boolean;
  inferred?: boolean;
}

export interface ExperimentQuestion {
  id: number;
  experiment_id: number;
  question: string;
  related_field: string;
  severity: string;
  status: string;
  user_answer?: string | null;
  created_at: string;
  answered_at?: string | null;
}

export interface Experiment {
  id: number;
  title: string;
  category?: string | null;
  objective?: string | null;
  materials: (MaterialOrEquipmentItem | string)[];
  equipment: (MaterialOrEquipmentItem | string)[];
  quantities: (QuantityItem | string)[];
  conditions: Record<string, string>;
  experiment_date?: string | null;
  procedure: string[];
  observations: string[];
  results: string[];
  original_notes: string;
  confirmed_corrections: Array<{ timestamp: string; fields: string[]; note: string }>;
  safety_notes: string[];
  inferred_notes: string[];
  completeness_score: number;
  status: string;
  created_at: string;
  updated_at: string;
  questions: ExperimentQuestion[];
}

export interface ExperimentSummary {
  id: number;
  title: string;
  category?: string | null;
  objective?: string | null;
  completeness_score: number;
  status: string;
  unanswered_questions_count: number;
  created_at: string;
  updated_at: string;
}

export interface LabScan {
  id: number;
  experiment_id?: number | null;
  filename?: string | null;
  mime_type?: string | null;
  extracted_original_text: string;
  corrected_text: string;
  spelling_grammar_errors: Array<{ original: string; corrected: string; explanation: string }>;
  unclear_handwriting_flags: string[];
  terminology_issues: Array<{ term: string; suggested_term: string; reason: string }>;
  created_at: string;
}

export interface LabScanResponse {
  scan: LabScan;
  created_experiment_id?: number | null;
}

export interface StudyQuestionItem {
  id: number;
  question_text: string;
  student_answer?: string | null;
  status: 'correct' | 'incorrect' | 'needs_review' | 'unclear' | 'solved' | string;
  is_correct?: boolean | null;
  step_by_step_solution: string[];
  concept_explanation: string;
  formulas_used: string[];
  final_answer: string;
  detected_mistakes: string[];
  corrected_answer?: string | null;
}

export interface StudyDoubt {
  id: number;
  study_record_id?: number | null;
  mode: string;
  user_input: string;
  ai_response: string;
  is_correct?: boolean | null;
  feedback_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface StudyRecord {
  id: number;
  title: string;
  source_type: string;
  source_filename?: string | null;
  source_mime_type?: string | null;
  extracted_original_text: string;
  subject: string;
  topic: string;
  detected_workflow: string;
  detected_questions: StudyQuestionItem[];
  detected_mistakes: string[];
  unclear_segments: string[];
  final_corrected_notes: string;
  summary_notes: Record<string, unknown>;
  important_questions: Array<{ question: string; difficulty: string; answer: string; key_concept: string }>;
  quiz_questions: QuizQuestion[];
  flashcards: FlashcardItem[];
  language_settings: Partial<LanguageConfig>;
  created_at: string;
  updated_at: string;
  doubts: StudyDoubt[];
}

export interface StudyRecordSummary {
  id: number;
  title: string;
  subject: string;
  topic: string;
  source_type: string;
  detected_workflow: string;
  questions_count: number;
  created_at: string;
  updated_at: string;
}

export interface QuizQuestion {
  id: number;
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
}

export interface FlashcardItem {
  id: number;
  front: string;
  back: string;
  hint?: string;
}

export interface GapItem {
  field: string;
  issue_type: string;
  severity: string;
  description: string;
  suggested_question: string;
}

export interface GapAnalysisResult {
  experiment_id: number;
  completeness_score: number;
  documented_fields: string[];
  missing_fields: string[];
  gaps: GapItem[];
  unanswered_questions: ExperimentQuestion[];
}

export interface AnalyzeNotesResponse {
  session_id: string;
  experiment: Experiment;
  gap_analysis: GapAnalysisResult;
  next_questions: string[];
  assistant_summary: string;
  safety_reminders: string[];
  tool_calls_executed: string[];
}

export interface FollowUpResponse {
  session_id: string;
  experiment: Experiment;
  updated_fields: string[];
  answered_question_ids: number[];
  remaining_questions: ExperimentQuestion[];
  assistant_reply: string;
  safety_reminders: string[];
  tool_calls_executed: string[];
}

export interface ChatResponse {
  session_id: string;
  experiment_id?: number | null;
  reply: string;
  uncertainty_notes: string[];
  safety_reminders: string[];
  tool_calls_executed: string[];
  referenced_experiment_ids: number[];
}

export interface MemorySearchResponse {
  query: string;
  answer: string;
  matched_experiments: Experiment[];
  citations: string[];
}

export interface ReproducibilityEvaluation {
  experiment_id: number;
  completeness_percentage: number;
  reproducibility_rating: string;
  documented_fields: string[];
  missing_fields: string[];
  ambiguous_fields: string[];
  unresolved_questions: string[];
  reproducibility_concerns: string[];
  suggested_improvements: string[];
  assessment_disclaimer: string;
}

export interface CompareExperimentsResponse {
  experiment_a_id: number;
  experiment_a_title: string;
  experiment_b_id: number;
  experiment_b_title: string;
  summary: string;
  similarities: string[];
  differences: string[];
  measurement_comparison: Array<{
    experiment_id: number;
    experiment_title: string;
    item?: string;
    value?: number | string | null;
    unit?: string | null;
    confirmed?: boolean;
  }>;
  missing_info_comparison: Record<string, string[]>;
  scientific_notes: string[];
}

export interface ReportOut {
  id: number;
  experiment_id: number;
  file_path: string;
  report_type: string;
  completeness_score: number;
  created_at: string;
  download_url?: string | null;
}

export interface ReportGeneratedResponse {
  report: ReportOut;
  json_report: Record<string, unknown>;
  missing_information_warnings: string[];
}

export interface HealthResponse {
  status: string;
  service: string;
  brand?: string;
  tagline: string;
  database: string;
  gemini_configured: boolean;
  gemini_model: string;
}
