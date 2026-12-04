import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  FlaskConical,
  Globe,
  Plus,
  Search,
  Trash2,
} from 'lucide-react';
import { api } from './api';
import { LabNotebookView } from './components/LabNotebookView';
import { MemoryCompareView } from './components/MemoryCompareView';
import { StudyAssistantView } from './components/StudyAssistantView';
import { StudyToolsView } from './components/StudyToolsView';
import type {
  Experiment,
  ExperimentSummary,
  HealthResponse,
  LabScan,
  LanguageConfig,
  ReportOut,
  ReproducibilityEvaluation,
  StudyDoubt,
  StudyRecord,
  StudyRecordSummary,
} from './types';

type ActiveView = 'notebook' | 'study' | 'tools' | 'memory';
type SidebarTab = 'experiments' | 'study';

const SUPPORTED_LANGUAGES = [
  'English',
  'Telugu',
  'Hindi',
  'Tamil',
  'Kannada',
  'Malayalam',
  'Bengali',
  'Marathi',
  'Spanish',
  'French',
  'Arabic',
];

export default function App() {
  const [activeView, setActiveView] = useState<ActiveView>('notebook');
  const [sidebarTab, setSidebarTab] = useState<SidebarTab>('experiments');

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [experiments, setExperiments] = useState<ExperimentSummary[]>([]);
  const [selectedExperiment, setSelectedExperiment] = useState<Experiment | null>(null);
  const [reports, setReports] = useState<ReportOut[]>([]);
  const [reproducibility, setReproducibility] = useState<ReproducibilityEvaluation | null>(null);

  const [studyRecords, setStudyRecords] = useState<StudyRecordSummary[]>([]);
  const [selectedStudyRecord, setSelectedStudyRecord] = useState<StudyRecord | null>(null);
  const [studyPreviewUrl, setStudyPreviewUrl] = useState<string | null>(null);

  const [isComposingLab, setIsComposingLab] = useState(true);
  const [isComposingStudy, setIsComposingStudy] = useState(true);
  const [filterText, setFilterText] = useState('');

  const [sessionId] = useState(() => `tracelab-${Math.random().toString(36).slice(2, 10)}`);

  const [language, setLanguage] = useState<LanguageConfig>({
    input_language: 'Auto-Detect',
    output_language: 'English',
    retain_english_terms: true,
    translation_mode: false,
    writing_style: 'native',
  });

  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [noticeBanner, setNoticeBanner] = useState<string | null>(null);

  async function refreshAll() {
    try {
      const [h, expList, studyList] = await Promise.all([
        api.health(),
        api.listExperiments(),
        api.listStudyRecords(),
      ]);
      setHealth(h);
      setExperiments(expList);
      setStudyRecords(studyList);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to reach TraceLab AI backend.');
    }
  }

  useEffect(() => {
    void refreshAll();
  }, []);

  // --- Lab Notebook Handlers ---

  async function selectExperiment(id: number) {
    setErrorBanner(null);
    setNoticeBanner(null);
    setBusyAction('load');
    try {
      const [exp, expReports] = await Promise.all([
        api.getExperiment(id),
        api.listExperimentReports(id),
      ]);
      setSelectedExperiment(exp);
      setReports(expReports);
      setReproducibility(null);
      setIsComposingLab(false);
      setSidebarTab('experiments');
      setActiveView('notebook');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to load experiment.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleAnalyzeNotes(notes: string, titleHint: string) {
    setErrorBanner(null);
    setNoticeBanner(null);
    setBusyAction('analyze');
    try {
      const res = await api.analyzeNotes({
        notes,
        session_id: sessionId,
        title_hint: titleHint || undefined,
      });
      setSelectedExperiment(res.experiment);
      setReports([]);
      setReproducibility(null);
      setIsComposingLab(false);
      setNoticeBanner(res.assistant_summary);
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Analysis failed.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleScanLabNotes(payload: {
    file: File | null;
    notes: string;
    createExperiment: boolean;
  }): Promise<LabScan | null> {
    setErrorBanner(null);
    setNoticeBanner(null);
    setBusyAction('scan');
    try {
      const res = await api.scanLabNotes({
        file: payload.file,
        notes: payload.notes,
        language,
        createExperiment: payload.createExperiment,
      });
      if (res.created_experiment_id) {
        const [exp, expReports] = await Promise.all([
          api.getExperiment(res.created_experiment_id),
          api.listExperimentReports(res.created_experiment_id),
        ]);
        setSelectedExperiment(exp);
        setReports(expReports);
        setReproducibility(null);
        setNoticeBanner(
          `Lab page scanned and Experiment #${res.created_experiment_id} created. Review original vs corrected comparison below or open the structured record.`,
        );
      } else {
        setNoticeBanner('Handwritten lab page scanned and terminology audited.');
      }
      await refreshAll();
      return res.scan;
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Lab note scan failed.');
      return null;
    } finally {
      setBusyAction(null);
    }
  }

  async function handleSubmitQuestionAnswer(questionId: number, answer: string) {
    if (!selectedExperiment) return;
    setErrorBanner(null);
    setNoticeBanner(null);
    setBusyAction(`followup-${questionId}`);
    try {
      const res = await api.submitFollowUp({
        experiment_id: selectedExperiment.id,
        question_id: questionId,
        answer,
        session_id: sessionId,
      });
      setSelectedExperiment(res.experiment);
      setNoticeBanner(res.assistant_reply);
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to submit follow-up.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleGeneralFollowUp(answer: string) {
    if (!selectedExperiment) return;
    setErrorBanner(null);
    setNoticeBanner(null);
    setBusyAction('followup-general');
    try {
      const res = await api.submitFollowUp({
        experiment_id: selectedExperiment.id,
        answer,
        session_id: sessionId,
      });
      setSelectedExperiment(res.experiment);
      setNoticeBanner(res.assistant_reply);
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to update experiment.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleDetectGaps() {
    if (!selectedExperiment) return;
    setErrorBanner(null);
    setBusyAction('gaps');
    try {
      await api.detectGaps(selectedExperiment.id);
      const refreshed = await api.getExperiment(selectedExperiment.id);
      setSelectedExperiment(refreshed);
      setNoticeBanner(`Gap inspection updated. Completeness score: ${refreshed.completeness_score}%.`);
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Gap detection failed.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleEvaluateReproducibility() {
    if (!selectedExperiment) return;
    setErrorBanner(null);
    setBusyAction('reproducibility');
    try {
      const res = await api.evaluateReproducibility(selectedExperiment.id);
      setReproducibility(res);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Reproducibility evaluation failed.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleGenerateReport(reportType: 'pdf' | 'json') {
    if (!selectedExperiment) return;
    setErrorBanner(null);
    setBusyAction('report');
    try {
      const res = await api.generateReport(selectedExperiment.id, reportType);
      const updatedReports = await api.listExperimentReports(selectedExperiment.id);
      setReports(updatedReports);
      setNoticeBanner(
        `Generated ${reportType.toUpperCase()} report #${res.report.id} with ${res.missing_information_warnings.length} documented warning(s).`,
      );
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Report generation failed.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleDeleteExperiment(id: number) {
    setErrorBanner(null);
    setBusyAction(`delete-exp-${id}`);
    try {
      await api.deleteExperiment(id);
      if (selectedExperiment?.id === id) {
        setSelectedExperiment(null);
        setIsComposingLab(true);
      }
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Delete failed.');
    } finally {
      setBusyAction(null);
    }
  }

  // --- Universal Study Assistant Handlers ---

  async function selectStudyRecord(id: number) {
    setErrorBanner(null);
    setNoticeBanner(null);
    setBusyAction('load-study');
    try {
      const rec = await api.getStudyRecord(id);
      setSelectedStudyRecord(rec);
      setStudyPreviewUrl(null);
      setIsComposingStudy(false);
      setSidebarTab('study');
      setActiveView('study');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to load study record.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleProcessStudyMaterial(payload: {
    file: File | null;
    notes: string;
    titleHint: string;
    previewUrl: string | null;
  }) {
    setErrorBanner(null);
    setNoticeBanner(null);
    setBusyAction('study-process');
    try {
      const rec = await api.processStudyMaterial({
        file: payload.file,
        notes: payload.notes,
        titleHint: payload.titleHint,
        language,
      });
      setSelectedStudyRecord(rec);
      setStudyPreviewUrl(payload.previewUrl);
      setIsComposingStudy(false);
      setSidebarTab('study');
      setNoticeBanner(
        `Processed ${rec.subject} (${rec.topic}) in ${rec.language_settings?.output_language || language.output_language}.`,
      );
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Study material processing failed.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleSaveStudyEdits(studyId: number, notes: string, title: string) {
    setErrorBanner(null);
    setBusyAction('study-save');
    try {
      const updated = await api.updateStudyRecord(studyId, {
        title,
        final_corrected_notes: notes,
      });
      setSelectedStudyRecord(updated);
      setNoticeBanner('Study record edits saved to SQLite memory.');
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to save study edits.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleExportStudyPdf(studyId: number): Promise<string | null> {
    setErrorBanner(null);
    setBusyAction('study-pdf');
    try {
      const res = await api.exportStudyPdf(studyId);
      setNoticeBanner(`Study Report PDF generated (${res.filename}).`);
      return res.download_url;
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to export Study PDF.');
      return null;
    } finally {
      setBusyAction(null);
    }
  }

  async function handleAskStudyDoubt(studyId: number, question: string): Promise<StudyDoubt | null> {
    setErrorBanner(null);
    setBusyAction('study-doubt');
    try {
      const doubt = await api.solveDoubt({
        question,
        study_record_id: studyId,
        language,
      });
      const refreshed = await api.getStudyRecord(studyId);
      setSelectedStudyRecord(refreshed);
      return doubt;
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Follow-up doubt request failed.');
      return null;
    } finally {
      setBusyAction(null);
    }
  }

  async function handleDeleteStudyRecord(id: number) {
    setErrorBanner(null);
    setBusyAction(`delete-study-${id}`);
    try {
      await api.deleteStudyRecord(id);
      if (selectedStudyRecord?.id === id) {
        setSelectedStudyRecord(null);
        setIsComposingStudy(true);
      }
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Delete failed.');
    } finally {
      setBusyAction(null);
    }
  }

  // --- Filtered Sidebar Lists ---

  const filteredExperiments = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    if (!q) return experiments;
    return experiments.filter(
      (exp) =>
        exp.title.toLowerCase().includes(q) ||
        (exp.category || '').toLowerCase().includes(q) ||
        String(exp.id) === q,
    );
  }, [experiments, filterText]);

  const filteredStudyRecords = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    if (!q) return studyRecords;
    return studyRecords.filter(
      (rec) =>
        rec.title.toLowerCase().includes(q) ||
        rec.subject.toLowerCase().includes(q) ||
        rec.topic.toLowerCase().includes(q) ||
        String(rec.id) === q,
    );
  }, [studyRecords, filterText]);

  function handlePrimaryNewAction() {
    setErrorBanner(null);
    setNoticeBanner(null);
    if (activeView === 'study' || activeView === 'tools') {
      setActiveView('study');
      setSidebarTab('study');
      setIsComposingStudy(true);
    } else {
      setActiveView('notebook');
      setSidebarTab('experiments');
      setIsComposingLab(true);
    }
  }

  return (
    <div className="min-h-screen flex flex-col text-slate-100">
      {/* Strict Three-Zone Top Bar */}
      <header className="bg-slate-950/90 backdrop-blur-md border-b border-slate-800/90 px-6 h-16 flex items-center justify-between gap-8 shrink-0">
        <a
          href="/"
          onClick={(e) => {
            e.preventDefault();
            setActiveView('notebook');
            setIsComposingLab(true);
          }}
          className="flex items-center gap-2.5 text-lg font-bold tracking-tight text-slate-100 whitespace-nowrap shrink-0"
        >
          <FlaskConical className="w-5 h-5 text-cyan-400" />
          <span>TraceLab AI</span>
        </a>

        <nav className="flex items-center gap-6 text-sm font-medium text-slate-400 overflow-x-auto">
          <button
            type="button"
            onClick={() => {
              setActiveView('notebook');
              setSidebarTab('experiments');
            }}
            className={`whitespace-nowrap shrink-0 py-1 border-b-2 transition-colors ${
              activeView === 'notebook'
                ? 'border-cyan-400 text-slate-100'
                : 'border-transparent hover:text-slate-200'
            }`}
          >
            Lab Notebook
          </button>
          <button
            type="button"
            onClick={() => {
              setActiveView('study');
              setSidebarTab('study');
            }}
            className={`whitespace-nowrap shrink-0 py-1 border-b-2 transition-colors ${
              activeView === 'study'
                ? 'border-cyan-400 text-slate-100'
                : 'border-transparent hover:text-slate-200'
            }`}
          >
            Study Assistant
          </button>
          <button
            type="button"
            onClick={() => {
              setActiveView('tools');
              setSidebarTab('study');
            }}
            className={`whitespace-nowrap shrink-0 py-1 border-b-2 transition-colors ${
              activeView === 'tools'
                ? 'border-cyan-400 text-slate-100'
                : 'border-transparent hover:text-slate-200'
            }`}
          >
            Study Tools
          </button>
          <button
            type="button"
            onClick={() => {
              setActiveView('memory');
              setSidebarTab('experiments');
            }}
            className={`whitespace-nowrap shrink-0 py-1 border-b-2 transition-colors ${
              activeView === 'memory'
                ? 'border-cyan-400 text-slate-100'
                : 'border-transparent hover:text-slate-200'
            }`}
          >
            Memory &amp; Compare
          </button>
          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            className="whitespace-nowrap shrink-0 py-1 border-b-2 border-transparent hover:text-slate-200 transition-colors"
          >
            API Docs
          </a>
        </nav>

        <div className="shrink-0">
          <button
            type="button"
            onClick={handlePrimaryNewAction}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 transition-colors whitespace-nowrap shrink-0"
          >
            <Plus className="w-4 h-4" />
            New Analysis
          </button>
        </div>
      </header>

      {/* Global Multilingual Intelligence Bar */}
      <div className="bg-slate-900/75 backdrop-blur-md border-b border-slate-800/80 px-6 py-2.5 flex flex-wrap items-center justify-between gap-4 text-xs">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-1.5 text-cyan-300 font-medium">
            <Globe className="w-3.5 h-3.5" />
            <span>Language Intelligence</span>
          </div>

          <label className="flex items-center gap-1.5 text-slate-400">
            <span>Input</span>
            <select
              value={language.input_language}
              onChange={(e) => setLanguage((p) => ({ ...p, input_language: e.target.value }))}
              className="px-2 py-1 bg-slate-950 border border-slate-800 rounded text-slate-200 focus:outline-none focus:border-blue-500"
            >
              <option value="Auto-Detect">Auto-Detect</option>
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang} value={lang}>
                  {lang}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-slate-400">
            <span>Output</span>
            <select
              value={language.output_language}
              onChange={(e) => setLanguage((p) => ({ ...p, output_language: e.target.value }))}
              className="px-2 py-1 bg-slate-950 border border-slate-800 rounded text-cyan-300 font-medium focus:outline-none focus:border-blue-500"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang} value={lang}>
                  {lang}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-slate-400">
            <span>Style</span>
            <select
              value={language.writing_style}
              onChange={(e) =>
                setLanguage((p) => ({
                  ...p,
                  writing_style: e.target.value as 'native' | 'transliterated' | 'bilingual',
                }))
              }
              className="px-2 py-1 bg-slate-950 border border-slate-800 rounded text-slate-200 focus:outline-none focus:border-blue-500"
            >
              <option value="native">Native Script</option>
              <option value="transliterated">Transliterated (Roman)</option>
              <option value="bilingual">Bilingual Paired</option>
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={language.retain_english_terms}
              onChange={(e) => setLanguage((p) => ({ ...p, retain_english_terms: e.target.checked }))}
              className="rounded border-slate-700 bg-slate-950 text-blue-600"
            />
            <span>Retain English technical terms</span>
          </label>

          <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={language.translation_mode}
              onChange={(e) => setLanguage((p) => ({ ...p, translation_mode: e.target.checked }))}
              className="rounded border-slate-700 bg-slate-950 text-blue-600"
            />
            <span>Translation mode</span>
          </label>
        </div>

        <div className="text-slate-400 font-mono hidden xl:block">
          Every Experiment. Every Subject. Every Language.
        </div>
      </div>

      {/* Main Split Console */}
      <div className="flex-1 flex flex-col lg:flex-row max-w-[1520px] w-full mx-auto">
        {/* Left Unified Records Index */}
        <aside className="w-full lg:w-[320px] shrink-0 bg-slate-900/60 backdrop-blur-md border-b lg:border-b-0 lg:border-r border-slate-800 flex flex-col">
          <div className="p-4 border-b border-slate-800 space-y-3">
            {/* Segmented Lab vs Study Switcher */}
            <div className="grid grid-cols-2 gap-1 p-1 bg-slate-950 border border-slate-800 rounded-md">
              <button
                type="button"
                onClick={() => setSidebarTab('experiments')}
                className={`inline-flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium rounded transition-colors ${
                  sidebarTab === 'experiments'
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <FlaskConical className="w-3.5 h-3.5" />
                Lab ({experiments.length})
              </button>
              <button
                type="button"
                onClick={() => setSidebarTab('study')}
                className={`inline-flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium rounded transition-colors ${
                  sidebarTab === 'study'
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <BookOpen className="w-3.5 h-3.5" />
                Study ({studyRecords.length})
              </button>
            </div>

            <div className="relative">
              <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={filterText}
                onChange={(e) => setFilterText(e.target.value)}
                placeholder={
                  sidebarTab === 'experiments'
                    ? 'Filter experiments by title or ID'
                    : 'Filter study records by subject or topic'
                }
                className="w-full pl-9 pr-3 py-2 text-xs bg-slate-950 border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>

          {/* List Items */}
          <div className="flex-1 overflow-y-auto divide-y divide-slate-800/80 max-h-[340px] lg:max-h-none">
            {sidebarTab === 'experiments' ? (
              filteredExperiments.length === 0 ? (
                <div className="p-5 text-xs text-slate-400 leading-relaxed">
                  No experiments saved yet. Paste raw lab notes or scan a handwritten notebook page to start.
                </div>
              ) : (
                filteredExperiments.map((exp) => {
                  const isSelected =
                    activeView === 'notebook' &&
                    !isComposingLab &&
                    selectedExperiment?.id === exp.id;
                  return (
                    <div
                      key={exp.id}
                      onClick={() => void selectExperiment(exp.id)}
                      className={`p-4 cursor-pointer flex items-start justify-between gap-3 transition-colors ${
                        isSelected ? 'bg-slate-800/70' : 'hover:bg-slate-800/40'
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-slate-100 truncate">{exp.title}</p>
                        <p className="mt-1 text-xs font-mono tabular-nums text-slate-400 truncate">
                          #{exp.id} · {exp.category || 'General'} ·{' '}
                          {exp.completeness_score.toFixed(0)}%
                          {exp.unanswered_questions_count > 0
                            ? ` · ${exp.unanswered_questions_count} open`
                            : ''}
                        </p>
                      </div>
                      <button
                        type="button"
                        aria-label={`Delete experiment ${exp.id}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDeleteExperiment(exp.id);
                        }}
                        className="p-1.5 text-slate-500 hover:text-rose-400 transition-colors shrink-0"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })
              )
            ) : filteredStudyRecords.length === 0 ? (
              <div className="p-5 text-xs text-slate-400 leading-relaxed">
                No study records saved yet. Upload notes, textbook photos, or a PDF in the Study Assistant.
              </div>
            ) : (
              filteredStudyRecords.map((rec) => {
                const isSelected =
                  activeView === 'study' &&
                  !isComposingStudy &&
                  selectedStudyRecord?.id === rec.id;
                return (
                  <div
                    key={rec.id}
                    onClick={() => void selectStudyRecord(rec.id)}
                    className={`p-4 cursor-pointer flex items-start justify-between gap-3 transition-colors ${
                      isSelected ? 'bg-slate-800/70' : 'hover:bg-slate-800/40'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-slate-100 truncate">{rec.title}</p>
                      <p className="mt-1 text-xs font-mono tabular-nums text-slate-400 truncate">
                        #{rec.id} · {rec.subject} · {rec.questions_count} Q
                      </p>
                    </div>
                    <button
                      type="button"
                      aria-label={`Delete study record ${rec.id}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        void handleDeleteStudyRecord(rec.id);
                      }}
                      className="p-1.5 text-slate-500 hover:text-rose-400 transition-colors shrink-0"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>

          {health && (
            <div className="p-4 border-t border-slate-800 bg-slate-950/70 text-xs text-slate-400 space-y-1.5">
              <div className="flex items-center justify-between">
                <span>Database</span>
                <span className="font-mono text-slate-200">
                  {health.database === 'connected' ? '● Connected' : '✖ Error'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span>Gemini Model</span>
                <span className="font-mono text-cyan-300">{health.gemini_model}</span>
              </div>
              {!health.gemini_configured && (
                <p className="text-amber-300 pt-1">
                  Gemini API key not configured. Add GEMINI_API_KEY in Secrets or .env.
                </p>
              )}
            </div>
          )}
        </aside>

        {/* Main Workspace */}
        <main className="flex-1 min-w-0 p-6 lg:p-8 space-y-6">
          {errorBanner && (
            <div className="p-4 bg-rose-950/40 border border-rose-500/40 rounded-lg flex items-start gap-3 text-sm text-rose-200">
              <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
              <div className="flex-1">{errorBanner}</div>
              <button
                type="button"
                onClick={() => setErrorBanner(null)}
                className="text-xs font-medium text-rose-300 hover:underline shrink-0"
              >
                Dismiss
              </button>
            </div>
          )}

          {noticeBanner && (
            <div className="p-4 bg-slate-900/80 border border-cyan-500/30 rounded-lg flex items-start gap-3 text-sm text-slate-200">
              <CheckCircle2 className="w-5 h-5 text-cyan-400 shrink-0 mt-0.5" />
              <div className="flex-1">{noticeBanner}</div>
              <button
                type="button"
                onClick={() => setNoticeBanner(null)}
                className="text-xs font-medium text-cyan-300 hover:underline shrink-0"
              >
                Dismiss
              </button>
            </div>
          )}

          {activeView === 'notebook' && (
            <LabNotebookView
              isComposing={isComposingLab}
              selectedExperiment={selectedExperiment}
              reports={reports}
              reproducibility={reproducibility}
              language={language}
              busyAction={busyAction}
              onAnalyzeNotes={handleAnalyzeNotes}
              onScanLabNotes={handleScanLabNotes}
              onSubmitQuestionAnswer={handleSubmitQuestionAnswer}
              onGeneralFollowUp={handleGeneralFollowUp}
              onDetectGaps={handleDetectGaps}
              onEvaluateReproducibility={handleEvaluateReproducibility}
              onGenerateReport={handleGenerateReport}
            />
          )}

          {activeView === 'study' && (
            <StudyAssistantView
              selectedRecord={selectedStudyRecord}
              isComposing={isComposingStudy}
              language={language}
              busyAction={busyAction}
              onProcessMaterial={handleProcessStudyMaterial}
              onSaveEdits={handleSaveStudyEdits}
              onExportPdf={handleExportStudyPdf}
              onAskDoubt={handleAskStudyDoubt}
              uploadedPreviewUrl={studyPreviewUrl}
            />
          )}

          {activeView === 'tools' && (
            <StudyToolsView
              studyRecords={studyRecords}
              activeStudyId={selectedStudyRecord?.id ?? null}
              language={language}
              onError={(msg) => setErrorBanner(msg)}
            />
          )}

          {activeView === 'memory' && (
            <MemoryCompareView
              experiments={experiments}
              selectedExperimentId={selectedExperiment?.id ?? null}
              sessionId={sessionId}
              onSelectExperiment={selectExperiment}
              onError={(msg) => setErrorBanner(msg)}
            />
          )}
        </main>
      </div>
    </div>
  );
}
