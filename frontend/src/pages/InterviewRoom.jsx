import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertCircle, ArrowDown, ArrowRight, ArrowUp, BarChart3, BookOpen, Bot, CheckCircle2, ChevronRight, Lightbulb,
  LogOut, MessageSquare, Mic, MicOff, Send, Sparkles, Square, Star, Timer, User, Volume2,
} from 'lucide-react'
import Robot from '../components/Robot'
import { useVoice } from '../hooks/useVoice'
import { api } from '../lib/api'
import { DECISIONS, LEVEL_LABEL } from '../lib/adaptive'

const DECISION_ICON = { increase: ArrowUp, decrease: ArrowDown, maintain: ArrowRight, fundamentals: BookOpen }

const clock = (s) => [s / 3600, (s % 3600) / 60, s % 60].map((n) => String(Math.floor(n)).padStart(2, '0')).join(':')

function Wave({ active, bars = 24 }) {
  return (
    <div className="flex h-8 items-center justify-center gap-1" aria-hidden="true">
      {Array.from({ length: bars }, (_, i) => (
        <span
          key={i}
          className={`w-1 rounded-full bg-indigo-400 ${active ? 'animate-pulse' : 'opacity-30'}`}
          style={{ height: 6 + ((i * 7) % 5) * 5, animationDelay: `${(i % 6) * 120}ms` }}
        />
      ))}
    </div>
  )
}

function Panel({ icon: Icon, title, badge, className = 'border-white/10 bg-slate-900', children }) {
  return (
    <section className={`rounded-2xl border p-4 ${className}`}>
      <div className="mb-3 flex items-center gap-2">
        <Icon size={18} className="text-indigo-300" />
        <h2 className="text-sm font-semibold">{title}</h2>
        {badge && <span className="ml-auto rounded-full bg-indigo-600/70 px-3 py-1 text-xs font-semibold">{badge}</span>}
      </div>
      {children}
    </section>
  )
}

function Note({ icon: Icon, title, color, text }) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/5 p-3">
      <div className={`flex items-center gap-1.5 text-xs font-semibold ${color}`}>
        <Icon size={15} /> {title}
      </div>
      <p className="mt-2 text-xs leading-relaxed text-slate-300">{text || 'Nothing to note.'}</p>
    </div>
  )
}

export default function InterviewRoom() {
  const { id } = useParams()
  const nav = useNavigate()
  const [iv, setIv] = useState(null)
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [seconds, setSeconds] = useState(0)
  const endRef = useRef(null)

  // server se aaya evaluation aakhri candidate message par lagao
  const withEval = (transcript, evaluation) => {
    if (!evaluation) return transcript
    const i = transcript.map((m) => m.role).lastIndexOf('candidate')
    return transcript.map((m, j) => (j === i ? { ...m, eval: evaluation } : m))
  }

  const voice = useVoice(id, {
    onFinal: (t) => setIv((p) => ({ ...p, transcript: [...p.transcript, { role: 'candidate', text: t }] })),
    onAiText: (t, msg) =>
      setIv((p) => ({
        ...p,
        transcript: [...withEval(p.transcript, msg.evaluation), { role: 'ai', text: t, level: msg.level }],
      })),
    onWarning: (msg) => setError(msg),
    onError: (msg) => {
      setError(msg)
      api(`/interviews/${id}`).then(setIv).catch(() => {}) // server ke saath transcript sync
    },
  })

  useEffect(() => {
    api(`/interviews/${id}`).then(setIv).catch((e) => setError(e.message))
  }, [id])

  const transcript = iv?.transcript ?? []
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [transcript.length, voice.state, sending])

  const total = iv?.config?.total_questions ?? 0
  const answered = transcript.filter((m) => m.role === 'candidate').length
  const done = !!iv && (iv.status !== 'in_progress' || answered >= total)
  const voiceOn = voice.state !== 'idle'

  useEffect(() => {
    if (done) return
    const t = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(t)
  }, [done])

  const send = async () => {
    const answer = text.trim()
    if (!answer || sending || done || voiceOn) return
    setError('')
    setSending(true)
    setText('')
    setIv((p) => ({ ...p, transcript: [...p.transcript, { role: 'candidate', text: answer }] }))
    try {
      const r = await api(`/interviews/${id}/answer`, { method: 'POST', body: { text: answer } })
      setIv((p) => ({
        ...p,
        transcript: [...withEval(p.transcript, r.evaluation), { role: 'ai', text: r.reply, level: r.level }],
      }))
    } catch (e) {
      setIv((p) => ({ ...p, transcript: p.transcript.slice(0, -1) }))
      setText(answer)
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  const finish = async () => {
    voice.stop()
    const r = await api(`/interviews/${id}/end`, { method: 'POST' }).catch(() => null)
    nav(r?.status === 'completed' ? `/interviews/${id}/report` : '/dashboard')
  }

  if (!iv) {
    return (
      <div className="grid min-h-screen place-items-center bg-slate-950 text-slate-300">
        {error ? (
          <div className="text-center">
            <p className="text-sm text-red-400">{error}</p>
            <Link to="/dashboard" className="mt-3 inline-block text-sm text-indigo-400 underline">
              Back to dashboard
            </Link>
          </div>
        ) : (
          'Loading...'
        )}
      </div>
    )
  }

  const last = transcript[transcript.length - 1]
  const thinking = sending || voice.state === 'thinking' || (voiceOn && last?.role === 'candidate')
  const question = [...transcript].reverse().find((m) => m.role === 'ai' && m.level)
  const level = question?.level ?? 'intermediate'
  const answer = [...transcript].reverse().find((m) => m.role === 'candidate')
  const ev = thinking ? null : answer?.eval
  const scored = ev?.is_answer
  const decision = ev && ev.decision !== 'final' ? DECISIONS[ev.decision] : null
  const DecisionIcon = DECISION_ICON[ev?.decision] ?? ArrowRight
  const status = done
    ? 'Interview complete'
    : thinking
      ? 'Evaluating your answer...'
      : { connecting: 'Starting voice...', speaking: 'AI is speaking...' }[voice.state] ?? 'Interview in Progress'

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-white lg:h-screen">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-6 py-3">
        <div className="flex items-center gap-2 font-bold">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-indigo-600">
            <Bot size={18} />
          </span>
          AI Interviewer
        </div>
        <div className="hidden items-center gap-2 text-sm text-slate-400 md:flex">
          Mock Interview <ChevronRight size={14} /> <span className="text-slate-100">Adaptive Difficulty</span>
        </div>
        <div className="flex items-center gap-4">
          <span className="rounded-full border border-indigo-500/40 px-3 py-1 text-xs text-indigo-200">
            Question {Math.min(answered + 1, total)} of {total}
          </span>
          <button onClick={finish} className="rounded-lg bg-red-600 px-4 py-1.5 text-xs font-semibold hover:bg-red-700">
            {done ? 'View Report' : 'End Interview'}
          </button>
        </div>
      </header>

      <main className="grid flex-1 gap-4 p-4 lg:min-h-0 lg:grid-cols-[1.1fr_1fr]">
        <section className="flex h-[36rem] min-h-0 flex-col rounded-2xl border border-white/10 bg-slate-900 lg:h-auto">
          <div className="flex items-center justify-between px-4 pt-4 text-xs">
            <span className="flex items-center gap-2 rounded-full bg-emerald-500/10 px-3 py-1 text-emerald-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" /> {status}
            </span>
            <span className="flex items-center gap-1.5 text-sm tabular-nums">
              <Timer size={16} /> {clock(seconds)}
            </span>
          </div>

          <div className="flex items-center justify-center gap-4 py-3">
            <Wave active={voice.state === 'speaking'} bars={12} />
            <div className="grid h-24 w-24 shrink-0 place-items-center rounded-full border-2 border-indigo-500 bg-indigo-500/15">
              <Robot className="h-20 w-16" />
            </div>
            <Wave active={voice.state === 'speaking'} bars={12} />
          </div>

          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 pb-3 text-sm leading-relaxed">
            {transcript.map((m, i) => {
              const ai = m.role === 'ai'
              return (
                <div key={i} className="flex items-start gap-3">
                  <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${ai ? 'bg-indigo-600' : 'bg-violet-600'}`}>
                    {ai ? <Bot size={18} /> : <User size={18} />}
                  </span>
                  <p className="flex-1 rounded-xl bg-white/5 px-4 py-2.5 text-slate-100">{m.text}</p>
                </div>
              )
            })}
            {voice.state === 'listening' && !done && !thinking && (
              <div className="rounded-xl border border-indigo-500 bg-indigo-500/10 p-3 text-center">
                <div className="flex items-center justify-center gap-2 font-medium">
                  {voice.muted ? <MicOff size={16} /> : <Mic size={16} />}
                  {voice.muted ? 'You are muted' : "You're speaking..."}
                </div>
                <Wave active={!voice.muted} />
                <p className="text-xs text-indigo-200">{voice.partial || "Speak clearly, I'm listening..."}</p>
              </div>
            )}
            <div ref={endRef} />
          </div>

          <div className="border-t border-white/10 p-3">
            {error && <p className="mb-2 text-center text-xs text-red-400">{error}</p>}
            {done ? (
              <div className="text-center">
                <button onClick={finish} className="rounded-lg bg-indigo-600 px-6 py-2.5 text-sm font-semibold hover:bg-indigo-700">
                  View Report
                </button>
              </div>
            ) : (
              <>
                <div className="grid grid-cols-3 items-center justify-items-center">
                  <button
                    onClick={voice.toggleMute}
                    disabled={!voiceOn}
                    className="flex items-center gap-2 rounded-full border border-white/10 px-4 py-2 text-xs disabled:opacity-40"
                  >
                    <MicOff size={15} /> {voice.muted ? 'Unmute' : 'Mute'}
                  </button>
                  <button onClick={voiceOn ? voice.stop : voice.start} className="flex flex-col items-center gap-1 text-xs">
                    <span className={`grid h-12 w-12 place-items-center rounded-full ${voiceOn ? 'bg-rose-600' : 'bg-indigo-600'}`}>
                      {voiceOn ? <Square size={18} /> : <Mic size={20} />}
                    </span>
                    {voiceOn ? 'Stop Recording' : 'Start Speaking'}
                  </button>
                  <button onClick={finish} className="flex items-center gap-2 rounded-full border border-white/10 px-4 py-2 text-xs">
                    <LogOut size={15} /> End Interview
                  </button>
                </div>
                {!voiceOn && (
                  <div className="mt-3 flex items-end gap-2">
                    <textarea
                      value={text}
                      onChange={(e) => setText(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && (e.ctrlKey || e.metaKey) && send()}
                      rows={2}
                      placeholder="Or type your answer... (Ctrl+Enter to send)"
                      className="flex-1 resize-none rounded-xl border border-white/10 bg-slate-950 px-4 py-2 text-sm outline-none placeholder:text-slate-500 focus:border-indigo-500"
                    />
                    <button
                      onClick={send}
                      disabled={sending || !text.trim()}
                      aria-label="Send answer"
                      className="grid h-11 w-11 place-items-center rounded-full bg-indigo-600 disabled:opacity-50"
                    >
                      <Send size={18} />
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </section>

        <div className="space-y-4 lg:overflow-y-auto">
          <Panel icon={BarChart3} title="Your Response Analysis" badge={scored ? `Score: ${ev.score}/10` : null}>
            {scored ? (
              <>
                <div className="grid gap-2 sm:grid-cols-3">
                  <Note icon={CheckCircle2} title="Strengths" color="text-emerald-300" text={ev.strength} />
                  <Note icon={AlertCircle} title="Areas to Improve" color="text-orange-300" text={ev.improve} />
                  <Note icon={Star} title="Communication" color="text-violet-300" text={ev.communication} />
                </div>
                <p className="mt-3 text-xs text-slate-400">
                  Correctness {ev.correctness}/10 · Depth {ev.depth}/10 · Clarity {ev.clarity}/10
                </p>
              </>
            ) : (
              <p className="text-sm text-slate-400">
                {thinking
                  ? 'Evaluating your answer...'
                  : !answer
                    ? 'Answer the first question to see your analysis.'
                    : 'No score for your last reply.'}
              </p>
            )}
          </Panel>

          {decision && (
            <Panel
              icon={Sparkles}
              title="Adaptive Decision"
              badge={`Next Level: ${LEVEL_LABEL[ev.next_level]}`}
              className="border-emerald-400/40 bg-indigo-950"
            >
              <div className="flex items-center gap-4">
                <span className="grid h-14 w-14 shrink-0 place-items-center rounded-full bg-blue-600">
                  <DecisionIcon size={26} />
                </span>
                <div>
                  <p className="text-sm">{ev.why}</p>
                  <p className="mt-1 text-xs text-indigo-300">Reason: {ev.reason}</p>
                </div>
              </div>
            </Panel>
          )}

          {answer && !done && !thinking && question && (
            <Panel icon={MessageSquare} title="Next Question" badge={LEVEL_LABEL[level]}>
              <div className="flex items-center gap-3 rounded-xl bg-white/5 p-3">
                <button
                  onClick={voice.replay}
                  disabled={voice.state !== 'listening' || !voice.hasAudio}
                  aria-label="Play question again"
                  className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-indigo-600/50 disabled:opacity-40"
                >
                  <Volume2 size={20} />
                </button>
                <p className="text-sm leading-relaxed">{question.text}</p>
              </div>
            </Panel>
          )}
        </div>
      </main>

      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-white/10 px-6 py-3 text-sm">
        <span className="flex items-center gap-2 text-indigo-200">
          <Lightbulb size={18} className="text-amber-300" /> Adaptive Learning · Questions get harder as you perform better!
        </span>
        <span className="rounded-full bg-indigo-600 px-4 py-1.5 text-xs font-semibold">Level: {LEVEL_LABEL[level]}</span>
      </footer>
    </div>
  )
}
