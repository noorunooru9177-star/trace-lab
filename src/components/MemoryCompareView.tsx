import { useState } from 'react';
import { GitCompare, MessageSquare, Search, Send } from 'lucide-react';
import { api } from '../api';
import type {
  CompareExperimentsResponse,
  ExperimentSummary,
  MemorySearchResponse,
} from '../types';

interface ChatTurn {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  tools?: string[];
  safetyReminders?: string[];
}

interface MemoryCompareViewProps {
  experiments: ExperimentSummary[];
  selectedExperimentId: number | null;
  sessionId: string;
  onSelectExperiment: (id: number) => Promise<void>;
  onError: (msg: string) => void;
}

export function MemoryCompareView({
  experiments,
  selectedExperimentId,
  sessionId,
  onSelectExperiment,
  onError,
}: MemoryCompareViewProps) {
  const [memoryQuery, setMemoryQuery] = useState('');
  const [memoryResult, setMemoryResult] = useState<MemorySearchResponse | null>(null);
  const [compareIdA, setCompareIdA] = useState<number | ''>(experiments[0]?.id ?? '');
  const [compareIdB, setCompareIdB] = useState<number | ''>(experiments[1]?.id ?? '');
  const [compareResult, setCompareResult] = useState<CompareExperimentsResponse | null>(null);

  const [chatTurns, setChatTurns] = useState<ChatTurn[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [busy, setBusy] = useState<string | null>(null);

  async function handleMemorySearch(e: React.FormEvent) {
    e.preventDefault();
    if (!memoryQuery.trim()) return;
    setBusy('memory');
    try {
      const res = await api.searchMemory(memoryQuery.trim());
      setMemoryResult(res);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Memory search failed.');
    } finally {
      setBusy(null);
    }
  }

  async function handleCompare(e: React.FormEvent) {
    e.preventDefault();
    if (compareIdA === '' || compareIdB === '') return;
    setBusy('compare');
    try {
      const res = await api.compareExperiments(Number(compareIdA), Number(compareIdB));
      setCompareResult(res);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Comparison failed.');
    } finally {
      setBusy(null);
    }
  }

  async function handleSendChat(e: React.FormEvent) {
    e.preventDefault();
    const message = chatInput.trim();
    if (!message) return;
    setChatTurns((p) => [...p, { id: `u-${Date.now()}`, role: 'user', text: message }]);
    setChatInput('');
    setBusy('chat');
    try {
      const res = await api.chat({
        message,
        session_id: sessionId,
        experiment_id: selectedExperimentId,
      });
      setChatTurns((p) => [
        ...p,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: res.reply,
          tools: res.tool_calls_executed,
          safetyReminders: res.safety_reminders,
        },
      ]);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Scientific reasoning chat failed.');
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Persistent Memory Search */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-4">
        <div>
          <h1 className="text-lg font-semibold text-slate-100">Persistent Laboratory Memory</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Query stored SQLite experiment records using natural language across sessions.
          </p>
        </div>

        <form onSubmit={handleMemorySearch} className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            value={memoryQuery}
            onChange={(e) => setMemoryQuery(e.target.value)}
            placeholder="e.g., What temperature did I record? or Show my resistance experiments"
            className="flex-1 px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100 focus:outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={busy === 'memory' || !memoryQuery.trim()}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
          >
            <Search className="w-4 h-4" />
            {busy === 'memory' ? 'Searching...' : 'Search Memory'}
          </button>
        </form>

        {memoryResult && (
          <div className="pt-4 border-t border-slate-800 space-y-3 text-sm">
            <p className="text-slate-100 leading-relaxed whitespace-pre-wrap">{memoryResult.answer}</p>
            {memoryResult.citations.length > 0 && (
              <div className="text-xs font-mono text-slate-400">
                Citations: {memoryResult.citations.join(' · ')}
              </div>
            )}
            <div className="flex flex-wrap gap-3">
              {memoryResult.matched_experiments.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => void onSelectExperiment(m.id)}
                  className="text-xs font-medium text-cyan-400 hover:underline"
                >
                  Open Experiment #{m.id}: {m.title}
                </button>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Side-by-Side Experiment Comparison */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-5">
        <div className="flex items-center gap-2">
          <GitCompare className="w-5 h-5 text-cyan-400" />
          <h2 className="text-lg font-semibold text-slate-100">Compare Stored Experiments</h2>
        </div>

        <form onSubmit={handleCompare} className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1">Experiment A</label>
            <select
              value={compareIdA}
              onChange={(e) => setCompareIdA(e.target.value ? Number(e.target.value) : '')}
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            >
              <option value="">Select experiment</option>
              {experiments.map((exp) => (
                <option key={exp.id} value={exp.id}>
                  #{exp.id} — {exp.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1">Experiment B</label>
            <select
              value={compareIdB}
              onChange={(e) => setCompareIdB(e.target.value ? Number(e.target.value) : '')}
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100"
            >
              <option value="">Select experiment</option>
              {experiments.map((exp) => (
                <option key={exp.id} value={exp.id}>
                  #{exp.id} — {exp.title}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            disabled={busy === 'compare' || compareIdA === '' || compareIdB === '' || compareIdA === compareIdB}
            className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
          >
            {busy === 'compare' ? 'Comparing...' : 'Compare'}
          </button>
        </form>

        {compareResult && (
          <div className="pt-4 border-t border-slate-800 space-y-4 text-sm">
            <p className="text-slate-100 leading-relaxed">{compareResult.summary}</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <h3 className="text-xs uppercase tracking-wider text-slate-400 mb-2">Similarities</h3>
                <ul className="space-y-1 text-slate-300 list-disc pl-5">
                  {compareResult.similarities.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h3 className="text-xs uppercase tracking-wider text-slate-400 mb-2">Differences</h3>
                <ul className="space-y-1 text-slate-300 list-disc pl-5">
                  {compareResult.differences.map((d, i) => (
                    <li key={i}>{d}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Scientific Reasoning Tool-Calling Chat */}
      <section className="bg-slate-900/75 backdrop-blur-md border border-slate-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-100">Scientific Reasoning Agent</h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Ask about observations, measurement discrepancies, or hypotheses. Uses controlled backend database tools.
            </p>
          </div>
          <MessageSquare className="w-5 h-5 text-cyan-400" />
        </div>

        {chatTurns.length > 0 && (
          <div className="space-y-3 max-h-80 overflow-y-auto">
            {chatTurns.map((t) => (
              <div
                key={t.id}
                className={`p-3.5 rounded-md border text-sm ${
                  t.role === 'user' ? 'bg-slate-950 border-slate-800 ml-8' : 'bg-slate-900 border-slate-700 mr-8'
                }`}
              >
                <div className="text-xs font-mono text-slate-400 mb-1">
                  {t.role === 'user' ? 'Researcher' : 'TraceLab AI'}
                  {t.tools && t.tools.length > 0 ? ` · Tools: ${t.tools.join(', ')}` : ''}
                </div>
                <div className="text-slate-100 whitespace-pre-wrap leading-relaxed">{t.text}</div>
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleSendChat} className="flex gap-2">
          <input
            type="text"
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            placeholder="Ask TraceLab AI about stored experiments or scientific reasoning..."
            className="flex-1 px-3.5 py-2.5 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100 focus:outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={busy === 'chat' || !chatInput.trim()}
            className="inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-500 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            {busy === 'chat' ? 'Thinking...' : 'Send'}
          </button>
        </form>
      </section>
    </div>
  );
}
