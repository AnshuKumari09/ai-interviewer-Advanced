import { DECISIONS, LEVEL_LABEL } from '../lib/adaptive'

export default function LearningJourney({ steps }) {
  return (
    <>
      <h2 className="mt-8 text-lg font-bold text-slate-900">Adaptive Learning Journey</h2>
      <p className="mt-1 text-sm text-slate-500">How the difficulty changed with each answer.</p>
      <ol className="mt-4 space-y-3 border-l-2 border-indigo-100 pl-5">
        {steps.map((s) => (
          <li key={s.number} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              <span className="text-slate-900">Q{s.number}</span>
              <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-indigo-700">{LEVEL_LABEL[s.level]}</span>
              {s.concept && <span className="font-medium text-slate-500">{s.concept}</span>}
              {s.is_answer && <span className="ml-auto text-slate-900">{s.score}/10</span>}
            </div>
            <p className="mt-2 text-sm text-slate-800">{s.question}</p>
            {s.is_answer && (
              <p className="mt-2 text-xs text-slate-500">
                Correctness {s.correctness} · Depth {s.depth} · Clarity {s.clarity}
              </p>
            )}
            <p className="mt-1 text-xs text-slate-600">{s.reason}</p>
            {DECISIONS[s.decision] && (
              <p className="mt-2 text-xs font-semibold text-indigo-600">
                {DECISIONS[s.decision]} ({LEVEL_LABEL[s.next_level]}): {s.why}
              </p>
            )}
          </li>
        ))}
      </ol>
    </>
  )
}
