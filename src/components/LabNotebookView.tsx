import { useState } from 'react';
import {
  Camera,
  ClipboardCheck,
  Download,
  FileText,
  FlaskConical,
  ShieldAlert,
  Upload,
} from 'lucide-react';
import type {
  Experiment,
  LabScan,
  LanguageConfig,
  MaterialOrEquipmentItem,
  QuantityItem,
  ReportOut,
  ReproducibilityEvaluation,
} from '../types';

const HACKATHON_DEMO_NOTE =
  'Today I tested a metal wire. Initial resistance was 4.2 ohms. I measured it three times at room temperature. The readings changed slightly.';

function formatNamedList(items: (MaterialOrEquipmentItem | string)[]): string[] {
  return items.map((item) => {
    if (typeof item === 'string') return item;
    const spec = item.specification ? ` (${item.specification})` : '';
    const tag = item.inferred ? ' [Inferred]' : item.confirmed === false ? ' [Unconfirmed]' : '';
    return `${item.name}${spec}${tag}`;
  });
}

function formatDateLabel(iso?: string | null): string {
  if (!iso) return 'Not recorded';
  try {
    return new Date(iso).toLocaleString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

interface LabNotebookViewProps {
  isComposing: boolean;
  selectedExperiment: Experiment | null;
  reports: ReportOut[];
  reproducibility: ReproducibilityEvaluation | null;
  language: LanguageConfig;
  busyAction: string | null;
  onAnalyzeNotes: (notes: string, titleHint: string) => Promise<void>;
  onScanLabNotes: (payload: {
    file: File | null;
    notes: string;
    createExperiment: boolean;
  }) => Promise<LabScan | null>;
  onSubmitQuestionAnswer: (questionId: number, answer: string) => Promise<void>;
  onGeneralFollowUp: (answer: string) => Promise<void>;
  onDetectGaps: () => Promise<void>;
  onEvaluateReproducibility: () => Promise<void>;
  onGenerateReport: (type: 'pdf' | 'json') => Promise<void>;
}

export function LabNotebookView({
  isComposing,
  selectedExperiment,
  reports,
  reproducibility,
  busyAction,
  onAnalyzeNotes,
  onScanLabNotes,
  onSubmitQuestionAnswer,
  onGeneralFollowUp,
  onDetectGaps,
  onEvaluateReproducibility,
  onGenerateReport,
}: LabNotebookViewProps) {
  const [composerTab, setComposerTab] = useState<'notes' | 'scanner'>('notes');
  const [rawNotes, setRawNotes] = useState('');
  const [titleHint, setTitleHint] = useState('');

  // Scanner state
  const [scanFile, setScanFile] = useState<File | null>(null);
  const [scanPreviewUrl, setScanPreviewUrl] = useState<string | null>(null);
  const [scanNotes, setScanNotes] = useState('');
  const [createExpOnScan, setCreateExpOnScan] = useState(true);
  const [lastScan, setLastScan] = useState<LabScan | null>(null);
  const [showScanCompare, setShowScanCompare] = useState(true);

  // Follow-up inputs
  const [followUpDrafts, setFollowUpDrafts] = useState<Record<number, string>>({});
  const [generalFollowUp, setGeneralFollowUp] = useState('');

  function handleFileChange(file: File | null) {
    setScanFile(file);
    if (file && file.type.startsWith('image/')) {
      setScanPreviewUrl(URL.createObjectURL(file));
    } else {
      setScanPreviewUrl(null);
    }
  }

  async function submitNotes(e: React.FormEvent) {
    e.preventDefault();
    if (!rawNotes.trim()) return;
    await onAnalyzeNotes(rawNotes.trim(), titleHint.trim());
    setRawNotes('');
    setTitleHint('');
  }

  async function submitScan(e: React.FormEvent) {
    e.preventDefault();
    if (!scanFile && !scanNotes.trim()) return;
    const result = await onScanLabNotes({
      file: scanFile,
      notes: scanNotes,
      createExperiment: createExpOnScan,
    });
    if (result) {
      setLastScan(result);
    }
  }

  if (isComposing || !selectedExperiment) {
    return (
      <div className="space-y-6 max-w-5xl">
        <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 lg:p-8">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-slate-800">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
                Lab Intelligence Notebook
              </h1>
              <p className="mt-1 text-sm text-slate-400">
                Capture messy bench notes or scan handwritten notebook photos. Original readings are always preserved verbatim.
              </p>
            </div>

            <div className="flex items-center gap-1 p-1 bg-slate-950 border border-slate-800 rounded-md shrink-0">
              <button
                type="button"
                onClick={() => setComposerTab('notes')}
                className={`px-3 py-1.5 text-xs font-medium rounded transition-colors whitespace-nowrap ${
                  composerTab === 'notes'
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-400 hover:text-slate-100'
                }`}
              >
                Raw Notes Analyzer
              </button>
              <button
                type="button"
                onClick={() => setComposerTab('scanner')}
                className={`px-3 py-1.5 text-xs font-medium rounded transition-colors whitespace-nowrap ${
                  composerTab === 'scanner'
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-400 hover:text-slate-100'
                }`}
              >
                Handwritten Page Scanner
              </button>
            </div>
          </div>

          {composerTab === 'notes' ? (
            <form onSubmit={submitNotes} className="mt-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label htmlFor="title-hint" className="text-sm font-medium text-slate-300">
                  Experiment Title (Optional)
                </label>
                <button
                  type="button"
                  onClick={() => {
                    setRawNotes(HACKATHON_DEMO_NOTE);
                    setTitleHint('Measuring the resistance of a metal wire');
                  }}
                  className="px-3 py-1.5 text-xs font-medium text-cyan-300 bg-slate-950 border border-cyan-500/30 rounded-md hover:border-cyan-400 transition-colors"
                >
                  Load Wire Resistance Demo
                </button>
              </div>

              <input
                id="title-hint"
                type="text"
                value={titleHint}
                onChange={(e) => setTitleHint(e.target.value)}
                placeholder="e.g., Measuring the resistance of a metal wire"
                className="w-full px-3.5 py-2.5 text-sm bg-slate-950/90 border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
              />

              <div>
                <label htmlFor="raw-notes" className="block text-sm font-medium text-slate-300 mb-1.5">
                  Raw Laboratory Notes
                </label>
                <textarea
                  id="raw-notes"
                  rows={6}
                  required
                  value={rawNotes}
                  onChange={(e) => setRawNotes(e.target.value)}
                  placeholder="Describe materials, quantities, units, conditions, procedure, and observations..."
                  className="w-full px-3.5 py-3 text-sm bg-slate-950/90 border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500 leading-relaxed"
                />
              </div>

              <div className="flex items-center justify-between gap-4 pt-1">
                <p className="text-xs text-slate-400">
                  TraceLab flags missing units, incomplete materials, and vague conditions without fabricating values.
                </p>
                <button
                  type="submit"
                  disabled={busyAction === 'analyze' || !rawNotes.trim()}
                  className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50 transition-colors whitespace-nowrap shrink-0"
                >
                  <FlaskConical className="w-4 h-4" />
                  {busyAction === 'analyze' ? 'Analyzing...' : 'Analyze Lab Notes'}
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={submitScan} className="mt-6 space-y-5">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <label className="flex flex-col items-center justify-center p-6 border border-dashed border-slate-700 rounded-md bg-slate-950/70 hover:border-cyan-500/60 transition-colors cursor-pointer text-center">
                  <Camera className="w-7 h-7 text-cyan-400 mb-2" />
                  <span className="text-sm font-medium text-slate-200">
                    {scanFile ? scanFile.name : 'Upload Lab Notebook Photo or PDF'}
                  </span>
                  <span className="text-xs text-slate-500 mt-1">PNG, JPG, WEBP, or PDF up to 15 MB</span>
                  <input
                    type="file"
                    accept="image/*,application/pdf"
                    className="hidden"
                    onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
                  />
                </label>

                <div className="space-y-3">
                  <label className="block text-sm font-medium text-slate-300">
                    Supplemental Text / Context (Optional)
                  </label>
                  <textarea
                    rows={4}
                    value={scanNotes}
                    onChange={(e) => setScanNotes(e.target.value)}
                    placeholder="Optional typed excerpt or lab page notes if not uploading an image..."
                    className="w-full px-3 py-2.5 text-sm bg-slate-950/90 border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
                  />
                  <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={createExpOnScan}
                      onChange={(e) => setCreateExpOnScan(e.target.checked)}
                      className="rounded border-slate-700 bg-slate-950 text-blue-500"
                    />
                    Also create a structured Experiment Record from this scan
                  </label>
                </div>
              </div>

              {scanPreviewUrl && (
                <div className="border border-slate-800 rounded-md p-3 bg-slate-950/80">
                  <p className="text-xs text-slate-400 mb-2">Uploaded Page Preview</p>
                  <img
                    src={scanPreviewUrl}
                    alt="Uploaded lab notebook page"
                    referrerPolicy="no-referrer"
                    className="max-h-56 rounded object-contain"
                  />
                </div>
              )}

              <div className="flex items-center justify-end">
                <button
                  type="submit"
                  disabled={busyAction === 'scan' || (!scanFile && !scanNotes.trim())}
                  className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50 transition-colors"
                >
                  <Upload className="w-4 h-4" />
                  {busyAction === 'scan' ? 'Scanning Handwriting...' : 'Scan & Audit Notes'}
                </button>
              </div>
            </form>
          )}
        </section>

        {lastScan && (
          <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-3">
              <div>
                <h2 className="text-base font-semibold text-slate-100">
                  Handwritten Lab Scan Result #{lastScan.id}
                </h2>
                <p className="text-xs font-mono text-slate-400 mt-0.5">
                  {lastScan.filename || 'Typed Excerpt'} · {lastScan.unclear_handwriting_flags.length} unclear flag(s) ·{' '}
                  {lastScan.spelling_grammar_errors.length} spelling/grammar fix(es) ·{' '}
                  {lastScan.terminology_issues.length} terminology check(s)
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowScanCompare((v) => !v)}
                className="px-3 py-1.5 text-xs font-medium text-cyan-300 bg-slate-950 border border-slate-700 rounded-md hover:border-cyan-500/50"
              >
                {showScanCompare ? 'Show Corrected Only' : 'Compare Original vs Corrected'}
              </button>
            </div>

            {lastScan.unclear_handwriting_flags.length > 0 && (
              <div className="p-4 bg-amber-950/30 border border-amber-500/30 rounded-md space-y-1">
                <p className="text-xs font-semibold text-amber-300">Unclear Handwriting Detected</p>
                {lastScan.unclear_handwriting_flags.map((flag, i) => (
                  <p key={i} className="text-sm text-amber-200">
                    • {flag}
                  </p>
                ))}
              </div>
            )}

            <div className={`grid gap-5 ${showScanCompare ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1'}`}>
              {showScanCompare && (
                <div>
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 mb-2">
                    Extracted Original Text (Verbatim)
                  </h3>
                  <pre className="p-4 bg-slate-950 border border-slate-800 rounded-md text-xs font-mono text-slate-300 whitespace-pre-wrap leading-relaxed">
                    {lastScan.extracted_original_text}
                  </pre>
                </div>
              )}
              <div>
                <h3 className="text-xs uppercase tracking-wider text-cyan-400 mb-2">
                  Corrected Laboratory Notes
                </h3>
                <pre className="p-4 bg-slate-950 border border-cyan-500/30 rounded-md text-xs font-mono text-slate-100 whitespace-pre-wrap leading-relaxed">
                  {lastScan.corrected_text}
                </pre>
              </div>
            </div>

            {(lastScan.spelling_grammar_errors.length > 0 || lastScan.terminology_issues.length > 0) && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5 pt-2 text-sm">
                <div>
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 mb-2">
                    Spelling &amp; Grammar Corrections
                  </h3>
                  <ul className="space-y-1.5 text-slate-300">
                    {lastScan.spelling_grammar_errors.map((err, i) => (
                      <li key={i}>
                        <span className="font-mono text-rose-300">{err.original}</span> →{' '}
                        <span className="font-mono text-emerald-300">{err.corrected}</span> ({err.explanation})
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 mb-2">
                    Scientific Terminology Checks
                  </h3>
                  <ul className="space-y-1.5 text-slate-300">
                    {lastScan.terminology_issues.map((term, i) => (
                      <li key={i}>
                        <span className="font-mono text-amber-300">{term.term}</span> →{' '}
                        <span className="font-mono text-cyan-300">{term.suggested_term}</span> ({term.reason})
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </section>
        )}
      </div>
    );
  }

  const unansweredQuestions = (selectedExperiment.questions || []).filter((q) => q.status === 'unanswered');
  const answeredQuestions = (selectedExperiment.questions || []).filter((q) => q.status === 'answered');

  return (
    <div className="space-y-6">
      {/* Experiment Record Header */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6">
        <div className="flex flex-col xl:flex-row xl:items-start justify-between gap-6">
          <div className="space-y-2 min-w-0">
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono tabular-nums text-slate-400">
              <span>Experiment #{selectedExperiment.id}</span>
              <span aria-hidden="true">·</span>
              <span>{selectedExperiment.category || 'Uncategorized'}</span>
              <span aria-hidden="true">·</span>
              <span>Date: {selectedExperiment.experiment_date || 'Missing'}</span>
              <span aria-hidden="true">·</span>
              <span
                className={
                  selectedExperiment.status === 'documented'
                    ? 'text-emerald-400 font-medium'
                    : 'text-amber-400 font-medium'
                }
              >
                {selectedExperiment.status === 'documented' ? '● Documented' : '▲ Needs Clarification'}
              </span>
            </div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
              {selectedExperiment.title}
            </h1>
            <p className="text-xs text-slate-500 font-mono tabular-nums">
              Updated {formatDateLabel(selectedExperiment.updated_at)}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <div className="px-4 py-2 bg-slate-950 border border-slate-800 rounded-md">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Completeness</div>
              <div className="text-xl font-mono font-semibold tabular-nums text-cyan-300">
                {selectedExperiment.completeness_score.toFixed(1)}%
              </div>
            </div>

            <button
              type="button"
              onClick={() => void onDetectGaps()}
              disabled={busyAction === 'gaps'}
              className="inline-flex items-center gap-2 px-3.5 py-2 text-sm font-medium text-slate-200 bg-slate-950 border border-slate-700 rounded-md hover:border-blue-500/60 transition-colors whitespace-nowrap"
            >
              <ClipboardCheck className="w-4 h-4" />
              {busyAction === 'gaps' ? 'Checking...' : 'Check Gaps'}
            </button>

            <button
              type="button"
              onClick={() => void onEvaluateReproducibility()}
              disabled={busyAction === 'reproducibility'}
              className="inline-flex items-center gap-2 px-3.5 py-2 text-sm font-medium text-slate-200 bg-slate-950 border border-slate-700 rounded-md hover:border-blue-500/60 transition-colors whitespace-nowrap"
            >
              <FileText className="w-4 h-4" />
              {busyAction === 'reproducibility' ? 'Evaluating...' : 'Reproducibility'}
            </button>

            <button
              type="button"
              onClick={() => void onGenerateReport('pdf')}
              disabled={busyAction === 'report'}
              className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 transition-colors whitespace-nowrap"
            >
              <Download className="w-4 h-4" />
              {busyAction === 'report' ? 'Generating...' : 'Export PDF'}
            </button>
          </div>
        </div>

        {selectedExperiment.safety_notes.length > 0 && (
          <div className="mt-5 p-4 bg-amber-950/30 border border-amber-500/30 rounded-md space-y-1.5">
            <div className="flex items-center gap-2 text-sm font-semibold text-amber-300">
              <ShieldAlert className="w-4 h-4 text-amber-400" />
              Laboratory Safety Reminders
            </div>
            {selectedExperiment.safety_notes.map((note, idx) => (
              <p key={idx} className="text-sm text-amber-200">
                {note}
              </p>
            ))}
          </div>
        )}

        {reports.length > 0 && (
          <div className="mt-5 pt-4 border-t border-slate-800 flex flex-wrap items-center gap-4 text-sm">
            <span className="font-medium text-slate-300">Exported Reports:</span>
            {reports.map((rep) => (
              <a
                key={rep.id}
                href={rep.download_url || `/api/reports/${rep.id}/download`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-cyan-400 hover:underline font-mono text-xs"
              >
                <Download className="w-3.5 h-3.5" />
                Report #{rep.id} ({rep.report_type.toUpperCase()} · {rep.completeness_score}%)
              </a>
            ))}
          </div>
        )}
      </section>

      {/* Open Clarification Questions */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100">
              Clarification Questions &amp; Follow-up
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Answers update Experiment #{selectedExperiment.id} directly without duplicating records.
            </p>
          </div>
          <span className="text-xs font-mono tabular-nums text-slate-400">
            {unansweredQuestions.length} open · {answeredQuestions.length} resolved
          </span>
        </div>

        {unansweredQuestions.length === 0 ? (
          <p className="text-sm text-emerald-400">
            ● All currently detected clarification questions have been answered.
          </p>
        ) : (
          <div className="divide-y divide-slate-800">
            {unansweredQuestions.map((q) => (
              <div key={q.id} className="py-4 first:pt-1 last:pb-1 space-y-2.5">
                <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-slate-400">
                  <span className={q.severity === 'critical' ? 'text-rose-400 font-medium' : 'text-amber-400'}>
                    {q.severity === 'critical' ? '✖ Critical' : '▲ Recommended'}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span>Field: {q.related_field}</span>
                </div>
                <p className="text-sm font-medium text-slate-100">{q.question}</p>
                <div className="flex flex-col sm:flex-row gap-2">
                  <input
                    type="text"
                    value={followUpDrafts[q.id] || ''}
                    onChange={(e) => setFollowUpDrafts((prev) => ({ ...prev, [q.id]: e.target.value }))}
                    placeholder="Enter confirmed detail, unit, or measurement..."
                    className="flex-1 px-3 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100 focus:outline-none focus:border-blue-500"
                  />
                  <button
                    type="button"
                    disabled={busyAction === `followup-${q.id}` || !(followUpDrafts[q.id] || '').trim()}
                    onClick={async () => {
                      const val = (followUpDrafts[q.id] || '').trim();
                      if (!val) return;
                      await onSubmitQuestionAnswer(q.id, val);
                      setFollowUpDrafts((prev) => ({ ...prev, [q.id]: '' }));
                    }}
                    className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50 transition-colors whitespace-nowrap"
                  >
                    {busyAction === `followup-${q.id}` ? 'Updating...' : 'Record Answer'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!generalFollowUp.trim()) return;
            await onGeneralFollowUp(generalFollowUp.trim());
            setGeneralFollowUp('');
          }}
          className="pt-3 border-t border-slate-800 flex gap-2"
        >
          <input
            type="text"
            value={generalFollowUp}
            onChange={(e) => setGeneralFollowUp(e.target.value)}
            placeholder="Add any confirmed correction, trial readings, equipment model, or exact temperature..."
            className="flex-1 px-3 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100 focus:outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={busyAction === 'followup-general' || !generalFollowUp.trim()}
            className="px-4 py-2 text-sm font-medium text-slate-200 bg-slate-800 border border-slate-700 rounded-md hover:bg-slate-700 disabled:opacity-50 transition-colors whitespace-nowrap"
          >
            {busyAction === 'followup-general' ? 'Saving...' : 'Update Record'}
          </button>
        </form>
      </section>

      {reproducibility && (
        <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-3">
            <div>
              <h2 className="text-base font-semibold text-slate-100">
                Reproducibility Documentation Assessment
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">{reproducibility.reproducibility_rating}</p>
            </div>
            <span className="font-mono text-lg font-semibold tabular-nums text-cyan-300">
              {reproducibility.completeness_percentage.toFixed(1)}%
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm">
            <div>
              <h3 className="font-medium text-slate-200 mb-2">Documentation Concerns</h3>
              <ul className="space-y-1.5 text-slate-300 list-disc pl-5">
                {reproducibility.reproducibility_concerns.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="font-medium text-slate-200 mb-2">Suggested Improvements</h3>
              <ul className="space-y-1.5 text-slate-300 list-disc pl-5">
                {reproducibility.suggested_improvements.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
          </div>

          <p className="text-xs text-slate-500 pt-2 border-t border-slate-800">
            {reproducibility.assessment_disclaimer}
          </p>
        </section>
      )}

      {/* Structured 10-Pillar Record */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-6">
        <h2 className="text-base font-semibold text-slate-100 border-b border-slate-800 pb-3">
          Structured Experiment Documentation
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm">
          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-1.5">Objective</h3>
            <p className={selectedExperiment.objective ? 'text-slate-100' : 'text-amber-400'}>
              {selectedExperiment.objective || 'Missing — objective not yet documented.'}
            </p>
          </div>

          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-1.5">
              Experimental Conditions
            </h3>
            {Object.keys(selectedExperiment.conditions || {}).length === 0 ? (
              <p className="text-amber-400">Missing — conditions not yet documented.</p>
            ) : (
              <dl className="space-y-1">
                {Object.entries(selectedExperiment.conditions).map(([k, v]) => (
                  <div key={k} className="flex gap-2">
                    <dt className="font-medium text-slate-300 capitalize">{k}:</dt>
                    <dd className="font-mono text-cyan-300">{String(v)}</dd>
                  </div>
                ))}
              </dl>
            )}
          </div>

          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-1.5">Materials</h3>
            {selectedExperiment.materials.length === 0 ? (
              <p className="text-amber-400">Missing — materials not documented.</p>
            ) : (
              <ul className="space-y-1 text-slate-200 list-disc pl-5">
                {formatNamedList(selectedExperiment.materials).map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
            )}
          </div>

          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-1.5">Equipment</h3>
            {selectedExperiment.equipment.length === 0 ? (
              <p className="text-amber-400">Missing — equipment not documented.</p>
            ) : (
              <ul className="space-y-1 text-slate-200 list-disc pl-5">
                {formatNamedList(selectedExperiment.equipment).map((eq, i) => (
                  <li key={i}>{eq}</li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div>
          <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
            Quantities &amp; Units
          </h3>
          {selectedExperiment.quantities.length === 0 ? (
            <p className="text-sm text-amber-400">Missing — no numeric quantities recorded.</p>
          ) : (
            <div className="overflow-x-auto border border-slate-800 rounded-md">
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-950 border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="py-2.5 px-4 font-medium">Parameter</th>
                    <th className="py-2.5 px-4 font-medium">Value</th>
                    <th className="py-2.5 px-4 font-medium">Unit</th>
                    <th className="py-2.5 px-4 font-medium">Provenance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {selectedExperiment.quantities.map((q, idx) => {
                    const obj: QuantityItem = typeof q === 'string' ? { item: q, raw_text: q } : q;
                    const statusLabel = obj.ambiguous ? '▲ Ambiguous' : obj.inferred ? 'Inferred' : 'Confirmed';
                    return (
                      <tr key={idx}>
                        <td className="py-2.5 px-4 text-slate-100">{obj.item}</td>
                        <td className="py-2.5 px-4 font-mono tabular-nums text-cyan-300 font-medium">
                          {obj.value !== undefined && obj.value !== null ? String(obj.value) : obj.raw_text || '—'}
                        </td>
                        <td className="py-2.5 px-4 font-mono text-slate-300">
                          {obj.unit || <span className="text-rose-400">Missing unit</span>}
                        </td>
                        <td className="py-2.5 px-4 text-xs text-slate-400">{statusLabel}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-sm pt-2">
          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-1.5">Procedure</h3>
            {selectedExperiment.procedure.length === 0 ? (
              <p className="text-amber-400">Missing — procedure not documented.</p>
            ) : (
              <ol className="space-y-1.5 text-slate-200 list-decimal pl-5">
                {selectedExperiment.procedure.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ol>
            )}
          </div>
          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-1.5">Observations</h3>
            {selectedExperiment.observations.length === 0 ? (
              <p className="text-amber-400">Missing — observations not documented.</p>
            ) : (
              <ul className="space-y-1.5 text-slate-200 list-disc pl-5">
                {selectedExperiment.observations.map((obs, i) => (
                  <li key={i}>{obs}</li>
                ))}
              </ul>
            )}
          </div>
          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-1.5">Results</h3>
            {selectedExperiment.results.length === 0 ? (
              <p className="text-amber-400">Missing — final results not documented.</p>
            ) : (
              <ul className="space-y-1.5 text-slate-200 list-disc pl-5">
                {selectedExperiment.results.map((res, i) => (
                  <li key={i}>{res}</li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="pt-4 border-t border-slate-800">
          <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
            Original Raw Notes (Immutable)
          </h3>
          <pre className="p-4 bg-slate-950 border border-slate-800 rounded-md text-xs font-mono text-slate-300 whitespace-pre-wrap leading-relaxed">
            {selectedExperiment.original_notes || '(No raw notes stored)'}
          </pre>
        </div>
      </section>
    </div>
  );
}
