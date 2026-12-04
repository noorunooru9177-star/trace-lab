import { useState } from 'react';
import {
  CheckCircle2,
  FileText,
  HelpCircle,
  Layers,
  Lightbulb,
  ListChecks,
  RotateCw,
  ShieldCheck,
  Sparkles,
  Target,
} from 'lucide-react';
import { api } from '../api';
import type {
  FlashcardItem,
  LanguageConfig,
  QuizQuestion,
  StudyDoubt,
  StudyRecordSummary,
} from '../types';

type ToolTab =
  | 'explain'
  | 'notes'
  | 'important'
  | 'quiz'
  | 'flashcards'
  | 'doubt'
  | 'verify'
  | 'pdf'
  | 'practice';

interface StudyToolsViewProps {
  studyRecords: StudyRecordSummary[];
  activeStudyId: number | null;
  language: LanguageConfig;
  onError: (msg: string) => void;
}

export function StudyToolsView({
  studyRecords,
  activeStudyId,
  language,
  onError,
}: StudyToolsViewProps) {
  const [tab, setTab] = useState<ToolTab>('explain');
  const [selectedRecordId, setSelectedRecordId] = useState<number | ''>(activeStudyId || '');
  const [busy, setBusy] = useState(false);

  // Inputs & outputs per tool
  const [conceptInput, setConceptInput] = useState('');
  const [explainOut, setExplainOut] = useState<{
    simple_explanation: string;
    key_intuition: string;
    formulas_or_rules: string[];
    worked_example: string;
    common_pitfalls: string[];
  } | null>(null);

  const [notesContent, setNotesContent] = useState('');
  const [notesOut, setNotesOut] = useState<{
    short_notes: string[];
    detailed_notes: string;
    chapter_summary: string;
    key_terms: Array<{ term: string; definition: string }>;
  } | null>(null);

  const [impContent, setImpContent] = useState('');
  const [impOut, setImpOut] = useState<
    Array<{ question: string; difficulty: string; answer: string; key_concept: string }>
  >([]);

  const [quizContent, setQuizContent] = useState('');
  const [quizDifficulty, setQuizDifficulty] = useState<'easy' | 'medium' | 'hard'>('medium');
  const [quizOut, setQuizOut] = useState<QuizQuestion[]>([]);
  const [quizSelections, setQuizSelections] = useState<Record<number, number>>({});
  const [quizSubmitted, setQuizSubmitted] = useState(false);

  const [fcContent, setFcContent] = useState('');
  const [fcOut, setFcOut] = useState<FlashcardItem[]>([]);
  const [flippedIds, setFlippedIds] = useState<Record<number, boolean>>({});

  const [doubtQuestion, setDoubtQuestion] = useState('');
  const [doubtFile, setDoubtFile] = useState<File | null>(null);
  const [doubtOut, setDoubtOut] = useState<StudyDoubt | null>(null);

  const [verifyQuestion, setVerifyQuestion] = useState('');
  const [verifyAnswerText, setVerifyAnswerText] = useState('');
  const [verifyOut, setVerifyOut] = useState<{
    status: string;
    is_correct: boolean | null;
    mistakes: string[];
    explanation: string;
    corrected_answer: string;
    step_by_step_solution: string[];
  } | null>(null);

  const [pdfQuestion, setPdfQuestion] = useState('');
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [pdfOut, setPdfOut] = useState<StudyDoubt | null>(null);

  const [practiceQuestion, setPracticeQuestion] = useState('');
  const [practiceAttempt, setPracticeAttempt] = useState('');
  const [practiceOut, setPracticeOut] = useState<StudyDoubt | null>(null);

  const recordIdArg = selectedRecordId ? Number(selectedRecordId) : null;

  async function runAction(fn: () => Promise<void>) {
    setBusy(true);
    try {
      await fn();
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Study tool request failed.');
    } finally {
      setBusy(false);
    }
  }

  const tabs: Array<{ id: ToolTab; label: string; icon: typeof Lightbulb }> = [
    { id: 'explain', label: 'Smart Explain', icon: Lightbulb },
    { id: 'notes', label: 'Notes Gen', icon: FileText },
    { id: 'important', label: 'Important Q&A', icon: HelpCircle },
    { id: 'quiz', label: 'AI Quiz', icon: ListChecks },
    { id: 'flashcards', label: 'Flashcards', icon: Layers },
    { id: 'doubt', label: 'Doubt Solver', icon: Sparkles },
    { id: 'verify', label: 'Verify Answer', icon: ShieldCheck },
    { id: 'pdf', label: 'PDF Assistant', icon: FileText },
    { id: 'practice', label: 'Practice Mode', icon: Target },
  ];

  const quizScore = quizOut.reduce(
    (acc, q) => acc + (quizSelections[q.id] === q.correct_index ? 1 : 0),
    0,
  );

  return (
    <div className="space-y-6 max-w-5xl">
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <h1 className="text-xl font-semibold text-slate-100">Universal Study Tools Suite</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Output language: <span className="text-cyan-300">{language.output_language}</span> · Bind to a saved Study Record or enter any topic directly.
            </p>
          </div>
          <select
            value={selectedRecordId}
            onChange={(e) => setSelectedRecordId(e.target.value ? Number(e.target.value) : '')}
            className="px-3 py-2 text-xs bg-slate-950 border border-slate-700 rounded-md text-slate-200 max-w-xs"
          >
            <option value="">No Study Record (Custom Input)</option>
            {studyRecords.map((r) => (
              <option key={r.id} value={r.id}>
                #{r.id} — {r.title} ({r.subject})
              </option>
            ))}
          </select>
        </div>

        {/* Segmented Tool Selector */}
        <div className="flex flex-wrap gap-1.5">
          {tabs.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                  tab === t.id
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-950 text-slate-300 border border-slate-800 hover:border-slate-700'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {/* A. Smart Explanation */}
        {tab === 'explain' && (
          <div className="space-y-4 pt-2">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!conceptInput.trim()) return;
                void runAction(async () => {
                  const res = await api.smartExplain({
                    topic_or_concept: conceptInput.trim(),
                    study_record_id: recordIdArg,
                    language,
                  });
                  setExplainOut(res);
                });
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={conceptInput}
                onChange={(e) => setConceptInput(e.target.value)}
                placeholder="Enter a difficult concept (e.g., Kirchhoff's Voltage Law, Recursion, Photosynthesis)..."
                className="flex-1 px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100 focus:outline-none focus:border-blue-500"
              />
              <button
                type="submit"
                disabled={busy || !conceptInput.trim()}
                className="px-4 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
              >
                {busy ? 'Explaining...' : 'Explain'}
              </button>
            </form>

            {explainOut && (
              <div className="p-5 bg-slate-950 border border-slate-800 rounded-md space-y-3 text-sm">
                <p className="text-slate-100 leading-relaxed">{explainOut.simple_explanation}</p>
                <div className="p-3 bg-slate-900 border border-slate-800 rounded text-xs text-cyan-200">
                  <span className="font-semibold">Key Intuition: </span>
                  {explainOut.key_intuition}
                </div>
                {explainOut.formulas_or_rules.length > 0 && (
                  <div className="text-xs font-mono text-cyan-300">
                    Formulas/Rules: {explainOut.formulas_or_rules.join(' · ')}
                  </div>
                )}
                {explainOut.worked_example && (
                  <p className="text-xs text-slate-300">
                    <span className="font-semibold text-slate-200">Worked Example: </span>
                    {explainOut.worked_example}
                  </p>
                )}
              </div>
            )}
          </div>
        )}

        {/* B. Notes Generator */}
        {tab === 'notes' && (
          <div className="space-y-4 pt-2">
            <textarea
              rows={3}
              value={notesContent}
              onChange={(e) => setNotesContent(e.target.value)}
              placeholder="Optional topic or chapter text (leave empty to use selected Study Record)..."
              className="w-full px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            />
            <button
              type="button"
              disabled={busy || (!recordIdArg && !notesContent.trim())}
              onClick={() =>
                void runAction(async () => {
                  const res = await api.generateNotes({
                    study_record_id: recordIdArg,
                    content: notesContent.trim() || undefined,
                    language,
                  });
                  setNotesOut(res);
                })
              }
              className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
            >
              {busy ? 'Generating Notes...' : 'Generate Short, Detailed & Chapter Notes'}
            </button>

            {notesOut && (
              <div className="space-y-4 pt-2 text-sm">
                <div className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-2">
                  <h3 className="text-xs uppercase tracking-wider text-cyan-400">Short Revision Notes</h3>
                  <ul className="list-disc pl-5 space-y-1 text-slate-200">
                    {notesOut.short_notes.map((n, i) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                </div>
                <div className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-2">
                  <h3 className="text-xs uppercase tracking-wider text-cyan-400">Chapter Summary</h3>
                  <p className="text-slate-200 leading-relaxed">{notesOut.chapter_summary}</p>
                </div>
                <div className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-2">
                  <h3 className="text-xs uppercase tracking-wider text-cyan-400">Detailed Notes</h3>
                  <p className="text-slate-200 whitespace-pre-wrap leading-relaxed">{notesOut.detailed_notes}</p>
                </div>
              </div>
            )}
          </div>
        )}

        {/* C. Important Questions */}
        {tab === 'important' && (
          <div className="space-y-4 pt-2">
            <textarea
              rows={3}
              value={impContent}
              onChange={(e) => setImpContent(e.target.value)}
              placeholder="Optional study text (leave empty to use selected Study Record)..."
              className="w-full px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            />
            <button
              type="button"
              disabled={busy || (!recordIdArg && !impContent.trim())}
              onClick={() =>
                void runAction(async () => {
                  const res = await api.generateImportantQuestions({
                    study_record_id: recordIdArg,
                    content: impContent.trim() || undefined,
                    language,
                  });
                  setImpOut(res.questions);
                })
              }
              className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
            >
              {busy ? 'Generating...' : 'Generate Important Questions & Answers'}
            </button>

            {impOut.length > 0 && (
              <div className="space-y-3">
                {impOut.map((item, i) => (
                  <div key={i} className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-1.5 text-sm">
                    <div className="text-xs font-mono text-cyan-400">
                      Q{i + 1} · {item.difficulty} · {item.key_concept}
                    </div>
                    <p className="font-medium text-slate-100">{item.question}</p>
                    <p className="text-slate-300 leading-relaxed">{item.answer}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* D. Interactive AI Quiz */}
        {tab === 'quiz' && (
          <div className="space-y-4 pt-2">
            <div className="flex flex-col sm:flex-row gap-3">
              <input
                type="text"
                value={quizContent}
                onChange={(e) => setQuizContent(e.target.value)}
                placeholder="Topic or text (optional if Study Record selected)..."
                className="flex-1 px-3.5 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
              />
              <select
                value={quizDifficulty}
                onChange={(e) => setQuizDifficulty(e.target.value as 'easy' | 'medium' | 'hard')}
                className="px-3 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-200"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
              <button
                type="button"
                disabled={busy || (!recordIdArg && !quizContent.trim())}
                onClick={() =>
                  void runAction(async () => {
                    const res = await api.generateQuiz({
                      study_record_id: recordIdArg,
                      content: quizContent.trim() || undefined,
                      difficulty: quizDifficulty,
                      language,
                    });
                    setQuizOut(res.quiz);
                    setQuizSelections({});
                    setQuizSubmitted(false);
                  })
                }
                className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
              >
                {busy ? 'Generating...' : 'Generate Quiz'}
              </button>
            </div>

            {quizOut.length > 0 && (
              <div className="space-y-4">
                {quizOut.map((q, idx) => {
                  const chosen = quizSelections[q.id];
                  return (
                    <div key={q.id} className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-2.5">
                      <p className="text-sm font-medium text-slate-100">
                        {idx + 1}. {q.question}
                      </p>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {q.options.map((opt, optIdx) => {
                          const isSelected = chosen === optIdx;
                          const isRight = q.correct_index === optIdx;
                          let style = 'bg-slate-900 border-slate-800 text-slate-300 hover:border-slate-600';
                          if (quizSubmitted) {
                            if (isRight) style = 'bg-emerald-950/40 border-emerald-500/60 text-emerald-200';
                            else if (isSelected) style = 'bg-rose-950/40 border-rose-500/60 text-rose-200';
                          } else if (isSelected) {
                            style = 'bg-blue-950/60 border-blue-500 text-blue-200';
                          }
                          return (
                            <button
                              key={optIdx}
                              type="button"
                              disabled={quizSubmitted}
                              onClick={() => setQuizSelections((p) => ({ ...p, [q.id]: optIdx }))}
                              className={`p-2.5 text-left text-xs border rounded-md transition-colors ${style}`}
                            >
                              {opt}
                            </button>
                          );
                        })}
                      </div>
                      {quizSubmitted && (
                        <p className="text-xs text-slate-400 pt-1">
                          Explanation: {q.explanation}
                        </p>
                      )}
                    </div>
                  );
                })}

                <div className="flex items-center justify-between pt-2">
                  {quizSubmitted ? (
                    <div className="text-sm font-mono text-cyan-300">
                      Score: {quizScore} / {quizOut.length}
                    </div>
                  ) : (
                    <span className="text-xs text-slate-400">Select an option for each question.</span>
                  )}
                  <button
                    type="button"
                    onClick={() => setQuizSubmitted(true)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-white bg-emerald-600 rounded-md hover:bg-emerald-500"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    Check Quiz Answers
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* E. Flashcards */}
        {tab === 'flashcards' && (
          <div className="space-y-4 pt-2">
            <div className="flex gap-2">
              <input
                type="text"
                value={fcContent}
                onChange={(e) => setFcContent(e.target.value)}
                placeholder="Topic or text (optional if Study Record selected)..."
                className="flex-1 px-3.5 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
              />
              <button
                type="button"
                disabled={busy || (!recordIdArg && !fcContent.trim())}
                onClick={() =>
                  void runAction(async () => {
                    const res = await api.generateFlashcards({
                      study_record_id: recordIdArg,
                      content: fcContent.trim() || undefined,
                      language,
                    });
                    setFcOut(res.flashcards);
                    setFlippedIds({});
                  })
                }
                className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
              >
                {busy ? 'Creating...' : 'Create Flashcards'}
              </button>
            </div>

            {fcOut.length > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {fcOut.map((card) => {
                  const flipped = !!flippedIds[card.id];
                  return (
                    <button
                      key={card.id}
                      type="button"
                      onClick={() => setFlippedIds((p) => ({ ...p, [card.id]: !flipped }))}
                      className="p-5 text-left bg-slate-950 border border-slate-800 hover:border-cyan-500/50 rounded-md space-y-2 transition-colors"
                    >
                      <div className="flex items-center justify-between text-xs font-mono text-cyan-400">
                        <span>{flipped ? 'Answer / Back' : 'Prompt / Front'}</span>
                        <RotateCw className="w-3.5 h-3.5" />
                      </div>
                      <p className="text-sm font-medium text-slate-100">
                        {flipped ? card.back : card.front}
                      </p>
                      {!flipped && card.hint && (
                        <p className="text-xs text-slate-500">Hint: {card.hint}</p>
                      )}
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* F. AI Doubt Solver (Text or Image/PDF) */}
        {tab === 'doubt' && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!doubtQuestion.trim()) return;
              void runAction(async () => {
                const res = await api.solveDoubt({
                  question: doubtQuestion.trim(),
                  study_record_id: recordIdArg,
                  file: doubtFile,
                  language,
                });
                setDoubtOut(res);
              });
            }}
            className="space-y-4 pt-2"
          >
            <textarea
              rows={3}
              value={doubtQuestion}
              onChange={(e) => setDoubtQuestion(e.target.value)}
              placeholder="Ask any academic doubt or paste code/math/chemistry problem..."
              className="w-full px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            />
            <div className="flex flex-wrap items-center justify-between gap-3">
              <input
                type="file"
                accept="image/*,application/pdf"
                onChange={(e) => setDoubtFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-400"
              />
              <button
                type="submit"
                disabled={busy || !doubtQuestion.trim()}
                className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
              >
                {busy ? 'Solving...' : 'Solve Doubt'}
              </button>
            </div>
            {doubtOut && (
              <div className="p-4 bg-slate-950 border border-slate-800 rounded-md text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
                {doubtOut.ai_response}
              </div>
            )}
          </form>
        )}

        {/* G. Answer Verification */}
        {tab === 'verify' && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!verifyQuestion.trim() || !verifyAnswerText.trim()) return;
              void runAction(async () => {
                const res = await api.verifyAnswer({
                  question: verifyQuestion.trim(),
                  student_answer: verifyAnswerText.trim(),
                  language,
                });
                setVerifyOut(res);
              });
            }}
            className="space-y-4 pt-2"
          >
            <input
              type="text"
              value={verifyQuestion}
              onChange={(e) => setVerifyQuestion(e.target.value)}
              placeholder="Original Question..."
              className="w-full px-3.5 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            />
            <textarea
              rows={3}
              value={verifyAnswerText}
              onChange={(e) => setVerifyAnswerText(e.target.value)}
              placeholder="Student's answer to verify..."
              className="w-full px-3.5 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            />
            <button
              type="submit"
              disabled={busy || !verifyQuestion.trim() || !verifyAnswerText.trim()}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
            >
              {busy ? 'Verifying...' : 'Verify Student Answer'}
            </button>

            {verifyOut && (
              <div className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-2 text-sm">
                <div className="font-mono text-xs text-cyan-300">Status: {verifyOut.status.toUpperCase()}</div>
                <p className="text-slate-200">{verifyOut.explanation}</p>
                {verifyOut.mistakes.length > 0 && (
                  <p className="text-xs text-rose-300">Mistakes: {verifyOut.mistakes.join('; ')}</p>
                )}
                <p className="text-xs font-mono text-emerald-300">
                  Corrected Answer: {verifyOut.corrected_answer}
                </p>
              </div>
            )}
          </form>
        )}

        {/* H. PDF Study Assistant */}
        {tab === 'pdf' && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!pdfQuestion.trim()) return;
              void runAction(async () => {
                const res = await api.askPdf({
                  question: pdfQuestion.trim(),
                  study_record_id: recordIdArg,
                  file: pdfFile,
                  language,
                });
                setPdfOut(res);
              });
            }}
            className="space-y-4 pt-2"
          >
            <div className="flex flex-wrap items-center gap-3">
              <input
                type="file"
                accept="application/pdf"
                onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-400"
              />
              <span className="text-xs text-slate-500">
                Or use the selected Study Record above.
              </span>
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={pdfQuestion}
                onChange={(e) => setPdfQuestion(e.target.value)}
                placeholder="Ask a question grounded in the uploaded PDF..."
                className="flex-1 px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
              />
              <button
                type="submit"
                disabled={busy || !pdfQuestion.trim() || (!pdfFile && !recordIdArg)}
                className="px-4 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
              >
                {busy ? 'Reading PDF...' : 'Ask PDF'}
              </button>
            </div>
            {pdfOut && (
              <div className="p-4 bg-slate-950 border border-slate-800 rounded-md text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
                {pdfOut.ai_response}
              </div>
            )}
          </form>
        )}

        {/* I. Practice Mode */}
        {tab === 'practice' && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!practiceQuestion.trim() || !practiceAttempt.trim()) return;
              void runAction(async () => {
                const res = await api.evaluatePractice({
                  question: practiceQuestion.trim(),
                  student_attempt: practiceAttempt.trim(),
                  study_record_id: recordIdArg,
                  language,
                });
                setPracticeOut(res);
              });
            }}
            className="space-y-4 pt-2"
          >
            <input
              type="text"
              value={practiceQuestion}
              onChange={(e) => setPracticeQuestion(e.target.value)}
              placeholder="Practice Question..."
              className="w-full px-3.5 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            />
            <textarea
              rows={3}
              value={practiceAttempt}
              onChange={(e) => setPracticeAttempt(e.target.value)}
              placeholder="Write your attempt or step-by-step work..."
              className="w-full px-3.5 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            />
            <button
              type="submit"
              disabled={busy || !practiceQuestion.trim() || !practiceAttempt.trim()}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
            >
              {busy ? 'Evaluating...' : 'Submit Practice Attempt'}
            </button>

            {practiceOut && (
              <div className="p-4 bg-slate-950 border border-slate-800 rounded-md space-y-2 text-sm">
                <div className="font-mono text-xs text-cyan-300">
                  {practiceOut.is_correct ? '● Correct Attempt' : '▲ Needs Revision'}
                </div>
                <p className="text-slate-200">{practiceOut.ai_response}</p>
                {practiceOut.feedback_json && Array.isArray(practiceOut.feedback_json.worked_solution) && (
                  <ol className="list-decimal pl-5 text-xs text-slate-400 space-y-1">
                    {(practiceOut.feedback_json.worked_solution as string[]).map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                )}
              </div>
            )}
          </form>
        )}
      </section>
    </div>
  );
}
