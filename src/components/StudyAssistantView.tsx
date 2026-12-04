import { useEffect, useState } from 'react';
import {
  BookOpen,
  Check,
  Copy,
  Download,
  FileUp,
  Save,
  Send,
  Sparkles,
} from 'lucide-react';
import type { LanguageConfig, StudyDoubt, StudyRecord } from '../types';

const DEMO_MIXED_WORKSHEET = `Physics & Math Practice Worksheet:
1. A copper resistor has voltage V = 12 V and resistance R = 4 ohms. Calculate current I.
Student Answer: I = V * R = 48 A.

2. Solve the quadratic equation: x^2 - 7x + 12 = 0.
(No answer written)

3. Balance the chemical equation: Fe + O2 -> Fe2O3`;

function statusLabel(status: string): { text: string; className: string } {
  const s = (status || '').toLowerCase();
  if (s === 'correct') return { text: '● Correct', className: 'text-emerald-400' };
  if (s === 'incorrect') return { text: '✖ Incorrect', className: 'text-rose-400' };
  if (s === 'needs_review') return { text: '▲ Needs Review', className: 'text-amber-400' };
  if (s === 'unclear') return { text: '? Unclear Content', className: 'text-cyan-400' };
  return { text: '◆ Solved Step-by-Step', className: 'text-blue-400' };
}

interface StudyAssistantViewProps {
  selectedRecord: StudyRecord | null;
  isComposing: boolean;
  language: LanguageConfig;
  busyAction: string | null;
  onProcessMaterial: (payload: {
    file: File | null;
    notes: string;
    titleHint: string;
    previewUrl: string | null;
  }) => Promise<void>;
  onSaveEdits: (studyId: number, notes: string, title: string) => Promise<void>;
  onExportPdf: (studyId: number) => Promise<string | null>;
  onAskDoubt: (studyId: number, question: string) => Promise<StudyDoubt | null>;
  uploadedPreviewUrl: string | null;
}

export function StudyAssistantView({
  selectedRecord,
  isComposing,
  language,
  busyAction,
  onProcessMaterial,
  onSaveEdits,
  onExportPdf,
  onAskDoubt,
  uploadedPreviewUrl,
}: StudyAssistantViewProps) {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [notes, setNotes] = useState('');
  const [titleHint, setTitleHint] = useState('');

  // Result Dashboard edit & compare controls
  const [editedNotes, setEditedNotes] = useState('');
  const [editedTitle, setEditedTitle] = useState('');
  const [compareMode, setCompareMode] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [pdfDownloadUrl, setPdfDownloadUrl] = useState<string | null>(null);
  const [followUpText, setFollowUpText] = useState('');

  useEffect(() => {
    if (selectedRecord) {
      setEditedNotes(selectedRecord.final_corrected_notes || '');
      setEditedTitle(selectedRecord.title || '');
      setPdfDownloadUrl(null);
    }
  }, [selectedRecord]);

  function handleSelectFile(next: File | null) {
    setFile(next);
    if (next && next.type.startsWith('image/')) {
      setPreviewUrl(URL.createObjectURL(next));
    } else {
      setPreviewUrl(null);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file && !notes.trim()) return;
    await onProcessMaterial({
      file,
      notes: notes.trim(),
      titleHint: titleHint.trim(),
      previewUrl,
    });
    setFile(null);
    setNotes('');
    setTitleHint('');
  }

  function handleCopy(id: string, text: string) {
    void navigator.clipboard?.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1600);
  }

  if (isComposing || !selectedRecord) {
    return (
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 lg:p-8 max-w-5xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-slate-800">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
              Universal Study Assistant
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Upload handwritten notes, textbook photos, PDFs, or worksheets in any subject. TraceLab AI automatically solves unanswered questions, verifies existing answers, and explains in{' '}
              <span className="text-cyan-300 font-medium">{language.output_language}</span>.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setNotes(DEMO_MIXED_WORKSHEET);
              setTitleHint('Physics & Math Mixed Worksheet');
            }}
            className="px-3.5 py-2 text-xs font-medium text-cyan-300 bg-slate-950 border border-cyan-500/30 rounded-md hover:border-cyan-400 transition-colors whitespace-nowrap shrink-0"
          >
            Load Mixed Worksheet Demo
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <label className="flex flex-col items-center justify-center p-6 border border-dashed border-slate-700 rounded-md bg-slate-950/70 hover:border-cyan-500/60 transition-colors cursor-pointer text-center">
              <FileUp className="w-7 h-7 text-cyan-400 mb-2" />
              <span className="text-sm font-medium text-slate-200">
                {file ? file.name : 'Upload Image, Textbook Photo, Worksheet, or PDF'}
              </span>
              <span className="text-xs text-slate-500 mt-1">
                Supports Mathematics, Physics, Chemistry, Biology, CS, English, History, Engineering &amp; more
              </span>
              <input
                type="file"
                accept="image/*,application/pdf"
                className="hidden"
                onChange={(e) => handleSelectFile(e.target.files?.[0] || null)}
              />
            </label>

            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-slate-300 mb-1">
                  Title (Optional)
                </label>
                <input
                  type="text"
                  value={titleHint}
                  onChange={(e) => setTitleHint(e.target.value)}
                  placeholder="Auto-detected if left blank"
                  className="w-full px-3 py-2 text-sm bg-slate-950/90 border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-300 mb-1">
                  Typed Notes, Code, or Questions
                </label>
                <textarea
                  rows={5}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Paste questions, student answers to verify, code to debug, or study notes..."
                  className="w-full px-3 py-2.5 text-sm bg-slate-950/90 border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500 leading-relaxed"
                />
              </div>
            </div>
          </div>

          {previewUrl && (
            <div className="border border-slate-800 rounded-md p-3 bg-slate-950/80">
              <p className="text-xs text-slate-400 mb-2">Uploaded Material Preview</p>
              <img
                src={previewUrl}
                alt="Study material preview"
                referrerPolicy="no-referrer"
                className="max-h-56 rounded object-contain"
              />
            </div>
          )}

          <div className="flex items-center justify-between gap-4 pt-1">
            <p className="text-xs text-slate-400">
              Automatic detection handles Questions-Only, Questions+Answers, Mixed worksheets, and Study Notes.
            </p>
            <button
              type="submit"
              disabled={busyAction === 'study-process' || (!file && !notes.trim())}
              className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50 transition-colors whitespace-nowrap shrink-0"
            >
              <Sparkles className="w-4 h-4" />
              {busyAction === 'study-process' ? 'Running 10-Step Pipeline...' : 'Process Study Material'}
            </button>
          </div>
        </form>
      </section>
    );
  }

  const workflowLabel: Record<string, string> = {
    questions_only: 'Workflow A · Solved Unanswered Questions',
    questions_with_answers: 'Workflow B · Verified Student Answers',
    mixed: 'Workflow A + B · Verified Answers & Solved Questions',
    study_notes: 'Study Notes Audit & Structuring',
  };

  return (
    <div className="space-y-6">
      {/* Header & Action Bar */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6">
        <div className="flex flex-col xl:flex-row xl:items-start justify-between gap-5">
          <div className="space-y-2 min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-slate-400">
              <span>Study #{selectedRecord.id}</span>
              <span aria-hidden="true">·</span>
              <span className="text-cyan-300">{selectedRecord.subject}</span>
              <span aria-hidden="true">·</span>
              <span>{selectedRecord.topic}</span>
              <span aria-hidden="true">·</span>
              <span>{workflowLabel[selectedRecord.detected_workflow] || selectedRecord.detected_workflow}</span>
            </div>
            <input
              type="text"
              value={editedTitle}
              onChange={(e) => setEditedTitle(e.target.value)}
              className="w-full text-xl font-semibold tracking-tight text-slate-100 bg-transparent border-b border-transparent hover:border-slate-700 focus:border-blue-500 focus:outline-none py-0.5"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={() => setCompareMode((v) => !v)}
              className="px-3 py-2 text-xs font-medium text-slate-200 bg-slate-950 border border-slate-700 rounded-md hover:border-cyan-500/50 whitespace-nowrap"
            >
              {compareMode ? 'Hide Comparison' : 'Compare Original vs Corrected'}
            </button>
            <button
              type="button"
              disabled={busyAction === 'study-save'}
              onClick={() => void onSaveEdits(selectedRecord.id, editedNotes, editedTitle)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-slate-100 bg-slate-800 border border-slate-700 rounded-md hover:bg-slate-700 whitespace-nowrap"
            >
              <Save className="w-3.5 h-3.5" />
              {busyAction === 'study-save' ? 'Saving...' : 'Save Notes'}
            </button>
            <button
              type="button"
              disabled={busyAction === 'study-pdf'}
              onClick={async () => {
                const url = await onExportPdf(selectedRecord.id);
                if (url) setPdfDownloadUrl(url);
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 whitespace-nowrap"
            >
              <Download className="w-3.5 h-3.5" />
              {busyAction === 'study-pdf' ? 'Exporting...' : 'Export PDF'}
            </button>
          </div>
        </div>

        {pdfDownloadUrl && (
          <div className="mt-4 pt-3 border-t border-slate-800 text-xs font-mono">
            <a
              href={pdfDownloadUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 text-cyan-400 hover:underline"
            >
              <Download className="w-3.5 h-3.5" />
              Download Generated Study PDF
            </a>
          </div>
        )}
      </section>

      {/* Panels 1 & 2: Original Uploaded Material + Extracted Original Text */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-200">1. Original Uploaded Material</h2>
          <p className="text-xs font-mono text-slate-400">
            Source: {selectedRecord.source_type.toUpperCase()}
            {selectedRecord.source_filename ? ` · ${selectedRecord.source_filename}` : ''}
          </p>
          {uploadedPreviewUrl ? (
            <img
              src={uploadedPreviewUrl}
              alt="Uploaded study page"
              referrerPolicy="no-referrer"
              className="max-h-60 rounded border border-slate-800 object-contain"
            />
          ) : (
            <p className="text-xs text-slate-400">
              {selectedRecord.source_filename
                ? `Uploaded file processed: ${selectedRecord.source_filename} (${selectedRecord.source_mime_type || 'document'})`
                : 'Typed study material submitted directly.'}
            </p>
          )}
        </div>

        <div className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-200">2. Extracted Original Text</h2>
            <button
              type="button"
              onClick={() => handleCopy('orig', selectedRecord.extracted_original_text)}
              className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-cyan-300"
            >
              {copiedId === 'orig' ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              {copiedId === 'orig' ? 'Copied' : 'Copy'}
            </button>
          </div>
          <pre className="p-3.5 bg-slate-950 border border-slate-800 rounded-md text-xs font-mono text-slate-300 whitespace-pre-wrap max-h-56 overflow-y-auto leading-relaxed">
            {selectedRecord.extracted_original_text || '(None)'}
          </pre>
        </div>
      </section>

      {/* Panels 4-8: Detected Questions, Student Answers, Verification, Step-by-Step Solutions & Corrected Answers */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-5">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <h2 className="text-base font-semibold text-slate-100">
            Questions, Answer Verification &amp; Step-by-Step Solutions
          </h2>
          <span className="text-xs font-mono tabular-nums text-slate-400">
            {selectedRecord.detected_questions.length} item(s)
          </span>
        </div>

        {selectedRecord.detected_questions.length === 0 ? (
          <p className="text-sm text-slate-400">
            No discrete questions detected — see Final Corrected Study Notes below.
          </p>
        ) : (
          <div className="space-y-5">
            {selectedRecord.detected_questions.map((q, idx) => {
              const badge = statusLabel(q.status);
              const answerToCopy = q.corrected_answer || q.final_answer || '';
              return (
                <div
                  key={q.id ?? idx}
                  className="p-5 bg-slate-950/75 border border-slate-800 rounded-md space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <span className={`text-xs font-mono font-medium ${badge.className}`}>
                      Q{idx + 1} · {badge.text}
                    </span>
                    {answerToCopy && (
                      <button
                        type="button"
                        onClick={() => handleCopy(`q-${idx}`, answerToCopy)}
                        className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-cyan-300"
                      >
                        {copiedId === `q-${idx}` ? (
                          <Check className="w-3.5 h-3.5" />
                        ) : (
                          <Copy className="w-3.5 h-3.5" />
                        )}
                        {copiedId === `q-${idx}` ? 'Copied Answer' : 'Copy Answer'}
                      </button>
                    )}
                  </div>

                  <p className="text-sm font-medium text-slate-100">{q.question_text}</p>

                  {q.student_answer && (
                    <div className="p-3 bg-slate-900 border border-slate-800 rounded text-xs">
                      <span className="font-semibold text-slate-400">Original Student Answer: </span>
                      <span className="font-mono text-slate-200">{q.student_answer}</span>
                    </div>
                  )}

                  {q.detected_mistakes && q.detected_mistakes.length > 0 && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/30 rounded text-xs text-rose-200 space-y-1">
                      <div className="font-semibold text-rose-300">Detected Mistakes</div>
                      {q.detected_mistakes.map((m, i) => (
                        <div key={i}>• {m}</div>
                      ))}
                    </div>
                  )}

                  {q.formulas_used && q.formulas_used.length > 0 && (
                    <div className="text-xs font-mono text-cyan-300">
                      Formulas: {q.formulas_used.join(' · ')}
                    </div>
                  )}

                  {q.step_by_step_solution && q.step_by_step_solution.length > 0 && (
                    <div className="space-y-1 text-sm text-slate-300">
                      <div className="text-xs uppercase tracking-wider text-slate-400">
                        Step-by-Step Solution
                      </div>
                      <ol className="list-decimal pl-5 space-y-1">
                        {q.step_by_step_solution.map((step, sIdx) => (
                          <li key={sIdx}>{step}</li>
                        ))}
                      </ol>
                    </div>
                  )}

                  {q.concept_explanation && (
                    <p className="text-xs text-slate-400 leading-relaxed">
                      <span className="text-slate-300 font-medium">Concept: </span>
                      {q.concept_explanation}
                    </p>
                  )}

                  {(q.corrected_answer || q.final_answer) && (
                    <div className="pt-2 border-t border-slate-800 text-sm">
                      <span className="text-xs uppercase tracking-wider text-emerald-400 font-medium">
                        {q.corrected_answer ? 'Corrected Answer: ' : 'Final Answer: '}
                      </span>
                      <span className="font-mono text-emerald-300 font-semibold">
                        {q.corrected_answer || q.final_answer}
                      </span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Panels 9 & 10: Detected Mistakes, Unclear Content & Editable Final Corrected Notes */}
      {(selectedRecord.detected_mistakes.length > 0 || selectedRecord.unclear_segments.length > 0) && (
        <section className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-slate-900/75 border border-slate-800 rounded-lg p-5 space-y-2">
            <h2 className="text-sm font-semibold text-rose-300">9. Detected Mistakes Summary</h2>
            {selectedRecord.detected_mistakes.length === 0 ? (
              <p className="text-xs text-slate-400">No mistakes flagged.</p>
            ) : (
              <ul className="space-y-1 text-sm text-slate-300 list-disc pl-5">
                {selectedRecord.detected_mistakes.map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
            )}
          </div>
          <div className="bg-slate-900/75 border border-slate-800 rounded-lg p-5 space-y-2">
            <h2 className="text-sm font-semibold text-amber-300">Unclear Content Flags</h2>
            {selectedRecord.unclear_segments.length === 0 ? (
              <p className="text-xs text-slate-400">All source text was legible.</p>
            ) : (
              <ul className="space-y-1 text-sm text-amber-200 list-disc pl-5">
                {selectedRecord.unclear_segments.map((u, i) => (
                  <li key={i}>{u}</li>
                ))}
              </ul>
            )}
          </div>
        </section>
      )}

      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-100">
            10. Final Corrected Study Notes (Editable)
          </h2>
          <button
            type="button"
            onClick={() => handleCopy('final-notes', editedNotes)}
            className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-cyan-300"
          >
            {copiedId === 'final-notes' ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
            {copiedId === 'final-notes' ? 'Copied Notes' : 'Copy Notes'}
          </button>
        </div>

        <div className={`grid gap-5 ${compareMode ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1'}`}>
          {compareMode && (
            <div>
              <p className="text-xs uppercase tracking-wider text-slate-400 mb-1.5">Original Extracted</p>
              <pre className="p-4 bg-slate-950 border border-slate-800 rounded-md text-xs font-mono text-slate-300 whitespace-pre-wrap h-56 overflow-y-auto">
                {selectedRecord.extracted_original_text}
              </pre>
            </div>
          )}
          <div>
            {compareMode && (
              <p className="text-xs uppercase tracking-wider text-cyan-400 mb-1.5">Corrected Notes</p>
            )}
            <textarea
              rows={8}
              value={editedNotes}
              onChange={(e) => setEditedNotes(e.target.value)}
              className="w-full p-4 bg-slate-950 border border-slate-800 rounded-md text-sm text-slate-100 focus:outline-none focus:border-blue-500 leading-relaxed"
            />
          </div>
        </div>
      </section>

      {/* Ask Follow-up Question on this Study Record */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-cyan-400" />
          <h2 className="text-base font-semibold text-slate-100">Ask Follow-up Question</h2>
        </div>

        {(selectedRecord.doubts || []).length > 0 && (
          <div className="space-y-3">
            {selectedRecord.doubts.map((d) => (
              <div key={d.id} className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-2 text-sm">
                <div className="text-xs font-mono text-cyan-400">Q: {d.user_input}</div>
                <div className="text-slate-200 whitespace-pre-wrap leading-relaxed">{d.ai_response}</div>
              </div>
            ))}
          </div>
        )}

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!followUpText.trim()) return;
            await onAskDoubt(selectedRecord.id, followUpText.trim());
            setFollowUpText('');
          }}
          className="flex gap-2"
        >
          <input
            type="text"
            value={followUpText}
            onChange={(e) => setFollowUpText(e.target.value)}
            placeholder={`Ask a follow-up question in ${language.output_language}...`}
            className="flex-1 px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100 focus:outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={busyAction === 'study-doubt' || !followUpText.trim()}
            className="inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            {busyAction === 'study-doubt' ? 'Thinking...' : 'Ask'}
          </button>
        </form>
      </section>
    </div>
  );
}
