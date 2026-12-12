import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertCircle, AlertTriangle, ArrowRight, Bookmark, BookmarkCheck, CheckCircle2, ChevronLeft, ChevronRight,
  Lightbulb, MessageCircle, RefreshCw, Sparkles,
} from 'lucide-react'
import { api } from '../lib/api'

const STAR = [
  { key: 'situation', label: 'Situation', hint: 'What was the problem?' },
  { key: 'task', label: 'Task', hint: 'What was your responsibility?' },
  { key: 'action', label: 'Action', hint: 'What did you do?' },
  { key: 'result', label: 'Result', hint: 'What was the outcome?' },
]

function Card({ tone, icon: Icon, title, badge, children }) {
  const t = {
    red: ['border-rose-200', 'bg-rose-50 text-rose-700'],
    green: ['border-emerald-200', 'bg-emerald-50 text-emerald-800'],
    amber: ['border-amber-200', 'bg-amber-50 text-amber-800'],
  }[tone]
  return (
    <section className={`overflow-hidden rounded-xl border bg-white shadow-sm ${t[0]}`}>
      <div className={`flex items-center gap-2 px-5 py-3 ${t[1]}`}>
        <Icon size={18} />
        <h2 className="text-sm font-bold">{title}</h2>
        {badge && <span className="ml-auto rounded-full bg-white/70 px-3 py-1 text-xs font-bold">{badge}</span>}
      </div>
      <div className="p-5 text-sm leading-relaxed text-slate-700">{children}</div>
    </section>
  )
}

function Points({ items, dot }) {
  if (!items.length) return <p className="text-slate-500">Nothing to show.</p>
  return (
    <ul className="space-y-2">
      {items.map((t, i) => (
        <li key={i} className="flex gap-2">
          <span className={`mt-2 h-2 w-2 shrink-0 rounded-full ${dot}`} />
          {t}
        </li>
      ))}
    </ul>
  )
}

export default function AnswerStudio() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [pos, setPos] = useState(0)
  const [results, setResults] = useState({}) // index -> analysis
  const [savedMap, setSavedMap] = useState({}) // index -> true
  const [errors, setErrors] = useState({}) // index -> message
  const [busy, setBusy] = useState({}) // index -> true
  const [draft, setDraft] = useState(null) // null = practice box band
  const [saving, setSaving] = useState(false)
  const [loadError, setLoadError] = useState('')

  const analyze = async (index, answer) => {
    setBusy((b) => ({ ...b, [index]: true }))
    setErrors((e) => ({ ...e, [index]: '' }))
    try {
      const r = await api(`/studio/${id}/${index}`, { method: 'POST', body: { answer: answer || null } })
      setResults((p) => ({ ...p, [index]: r }))
      setSavedMap((p) => ({ ...p, [index]: false }))
      return true
    } catch (e) {
      setErrors((p) => ({ ...p, [index]: e.message }))
      return false
    } finally {
      setBusy((b) => ({ ...b, [index]: false }))
    }
  }

  useEffect(() => {
    api(`/studio/${id}`)
      .then((d) => {
        const saved = d.items.filter((i) => i.saved)
        setResults(Object.fromEntries(saved.map((i) => [i.index, i.saved])))
        setSavedMap(Object.fromEntries(saved.map((i) => [i.index, true])))
        setData(d)
      })
      .catch((e) => setLoadError(e.message))
  }, [id])

  const item = data?.items[pos]
  const result = item && results[item.index]
  const loading = item && busy[item.index]
  const error = item && errors[item.index]

  // jis sawal par ho, uska analysis na ho to banao (ek baar)
  useEffect(() => {
    if (item && !results[item.index] && !busy[item.index] && !errors[item.index]) analyze(item.index)
  }, [item?.index])

  const go = (step) => {
    setDraft(null)
    setPos((p) => p + step)
  }

  const save = async () => {
    const index = item.index
    setSaving(true)
    try {
      await api(`/studio/${id}/${index}`, { method: 'PUT', body: result })
      setSavedMap((p) => ({ ...p, [index]: true }))
      setErrors((p) => ({ ...p, [index]: '' }))
    } catch (e) {
      setErrors((p) => ({ ...p, [index]: e.message }))
    } finally {
      setSaving(false)
    }
  }

  const submitPractice = async () => {
    if (await analyze(item.index, draft.trim())) setDraft(null)
  }

  const back = (
    <Link
      to={`/interviews/${id}/report`}
      className="flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-4 py-2 text-sm font-semibold text-indigo-600 hover:bg-indigo-50"
    >
      <ChevronLeft size={16} /> Back to Report
    </Link>
  )

  if (loadError) return <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{loadError}</p>
  if (!data) return <p className="text-sm text-slate-500">Loading...</p>
  if (!item) {
    return (
      <div className="mx-auto max-w-xl text-center">
        <p className="mb-4 text-sm text-slate-500">No answers were recorded in this interview.</p>
        <div className="flex justify-center">{back}</div>
      </div>
    )
  }

  const navBtn = 'grid h-9 w-9 place-items-center rounded-full border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-40'

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Sparkles size={30} className="text-indigo-600" />
        <div className="mr-auto">
          <h1 className="text-2xl font-bold text-slate-900">Answer Improvement Studio</h1>
          <p className="text-sm text-slate-500">Turn feedback into stronger interview answers</p>
        </div>
        {back}
      </div>

      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white px-5 py-3 shadow-sm">
        <div className="flex items-center gap-3">
          <button onClick={() => go(-1)} disabled={pos === 0} aria-label="Previous question" className={navBtn}>
            <ChevronLeft size={16} />
          </button>
          <span className="text-sm font-semibold text-slate-800">
            Question {pos + 1} of {data.items.length}
          </span>
          <button onClick={() => go(1)} disabled={pos === data.items.length - 1} aria-label="Next question" className={navBtn}>
            <ChevronRight size={16} />
          </button>
        </div>
        <div className="flex min-w-60 flex-1 items-start gap-2 text-sm font-semibold text-slate-900">
          <MessageCircle size={18} className="shrink-0 text-indigo-600" />
          {item.question}
        </div>
      </div>

      {error && (
        <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">
          {error}{' '}
          {!result && (
            <button onClick={() => analyze(item.index)} className="font-semibold underline">
              Try again
            </button>
          )}
        </p>
      )}

      <div className="grid gap-5 lg:grid-cols-2">
        <Card tone="red" icon={AlertCircle} title="YOUR ANSWER" badge={result && !loading ? `${result.score}/10` : null}>
          &ldquo;{result?.answer ?? item.answer}&rdquo;
        </Card>
        <Card tone="green" icon={CheckCircle2} title="IMPROVED ANSWER" badge="AI Suggested">
          {loading ? (
            <p className="text-slate-500">Analyzing your answer...</p>
          ) : result ? (
            <>
              <p>&ldquo;{result.improved_answer}&rdquo;</p>
              {result.improved_answer.includes('[') && (
                <p className="mt-3 text-xs text-slate-500">Fill the [brackets] with your real details.</p>
              )}
            </>
          ) : (
            <p className="text-slate-500">Not available yet.</p>
          )}
        </Card>
      </div>

      {result && !loading && (
        <>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card tone="amber" icon={AlertTriangle} title="What was missing?">
              <Points items={result.missing} dot="bg-orange-400" />
            </Card>
            <Card tone="green" icon={CheckCircle2} title="Why this is stronger">
              <Points items={result.stronger} dot="bg-emerald-500" />
            </Card>
          </div>

          {result.star_applicable && (
            <section className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-4">
              <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
                <Lightbulb size={18} className="text-indigo-600" /> Answer structure (STAR)
              </h2>
              <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {STAR.map((s, i) => {
                  const has = result.star[s.key]
                  return (
                    <li key={s.key} className="rounded-lg border border-indigo-100 bg-white p-3">
                      <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                        <span className="grid h-6 w-6 place-items-center rounded-full bg-indigo-600 text-xs text-white">{i + 1}</span>
                        {s.label}
                      </div>
                      <p className="mt-1 text-xs text-slate-500">{s.hint}</p>
                      <p className={`mt-1 text-xs font-medium ${has ? 'text-emerald-600' : 'text-amber-600'}`}>
                        {has ? 'In your answer' : 'Missing'}
                      </p>
                    </li>
                  )
                })}
              </ol>
            </section>
          )}
        </>
      )}

      {draft !== null && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <label htmlFor="practice" className="mb-2 block text-sm font-semibold text-slate-800">
            Answer again in your own words
          </label>
          <textarea
            id="practice"
            autoFocus
            rows={5}
            maxLength={3000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            className="w-full rounded-lg border border-slate-200 p-3 text-sm outline-none focus:border-indigo-500"
          />
          <div className="mt-3 flex gap-3">
            <button
              onClick={submitPractice}
              disabled={loading || !draft.trim()}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? 'Scoring...' : 'Score my new answer'}
            </button>
            <button onClick={() => setDraft(null)} className="text-sm font-semibold text-slate-500">
              Cancel
            </button>
          </div>
        </section>
      )}

      <div className="flex flex-wrap items-center gap-5">
        <button
          onClick={() => setDraft('')}
          disabled={loading || draft !== null}
          className="flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <RefreshCw size={16} /> Practice This Answer Again <ArrowRight size={16} />
        </button>
        <button
          onClick={save}
          disabled={!result || loading || saving || savedMap[item.index]}
          className="flex items-center gap-2 text-sm font-semibold text-indigo-600 disabled:opacity-60"
        >
          {savedMap[item.index] ? <BookmarkCheck size={16} /> : <Bookmark size={16} />}
          {savedMap[item.index] ? 'Saved' : saving ? 'Saving...' : 'Save improvement'}
        </button>
      </div>
    </div>
  )
}
