import { useEffect, useRef, useState } from 'react'
import { SLOT_LABEL, type CallDetail, type Decision } from './api'
import { Icon } from './Icon'
import type { Settings, Speed } from './playback'
import { canListen, listen } from './voice'

interface Props {
  call: CallDetail; busy: boolean; simulated: boolean; shown: number; settings: Settings
  onSettings: (change: Partial<Settings>) => void; onInterrupt: () => void; onTurn: (type: string, value?: string) => void; onWhy: (decision: Decision) => void; onClose: () => void
}

const KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9']
const KEY_HINTS: Record<string, string> = { '1': 'Confirm', '2': 'Cancel', '3': 'Move' }
const EXAMPLES = ['TV mein picture nahi aa rahi, gurudwara ke paas', 'मशीन से जलने की बदबू आ रही है', 'How much will the repair cost?', 'Actually, I will not be home', 'Come sometime after lunch, maybe', 'Do not call me again']
const LANGUAGES: Record<string, string> = { hi: 'Hindi', en: 'English', hinglish: 'Hinglish' }

function Wave({ live }: { live: boolean }) {
  return (
    <span aria-hidden="true" className="flex h-6 items-center gap-[3px]">
      {[0, .25, .5, .12, .38, .6, .2].map((delay, i) => <span key={i} style={{ animationDelay: `-${delay}s` }} className={`h-full w-[3px] origin-center rounded-full ${live ? 'animate-wave bg-mint' : 'scale-y-[.2] bg-night-soft'}`} />)}
    </span>
  )
}

function Timer({ since }: { since: string }) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => { const id = window.setInterval(() => setNow(Date.now()), 1000); return () => window.clearInterval(id) }, [])
  const seconds = Math.max(0, Math.floor((now - new Date(since).getTime()) / 1000))
  return <span className="tabular-nums">{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}</span>
}

function Understood({ data }: { data: Record<string, unknown> }) {
  const facts: [string, string][] = [
    ['Language', LANGUAGES[String(data.language)]], ['Intent', String(data.intent).replaceAll('_', ' ')], ['Problem', data.problem as string],
    ['Landmark', data.landmark as string], ['Slot', data.preferred_slot ? SLOT_LABEL[String(data.preferred_slot)] : data.slot_is_vague ? 'too vague' : ''], ['Danger', data.urgency_reason as string],
  ]
  return (
    <div className="mt-4">
      <h3 className="text-sm font-medium text-night-soft">What the agent understood</h3>
      <dl className="mt-1.5 grid grid-cols-[auto_1fr] gap-x-4 gap-y-0.5">
        {facts.filter(([, value]) => value).map(([name, value]) => <div key={name} className="contents"><dt className="text-night-soft">{name}</dt><dd className={`font-medium first-letter:uppercase ${name === 'Danger' ? 'text-coral' : ''}`}>{value}</dd></div>)}
      </dl>
    </div>
  )
}

export function PlaybackControls({ settings, onSettings }: { settings: Settings; onSettings: (change: Partial<Settings>) => void }) {
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
      <button type="button" aria-pressed={settings.sound} onClick={() => onSettings({ sound: !settings.sound })}
        className={`flex min-h-10 items-center gap-2 rounded-md px-3 font-semibold ${settings.sound ? 'bg-mint text-night' : 'border border-night-line text-night-soft'}`}><Icon name={settings.sound ? 'sound' : 'close'} className="size-[1.15rem]" />{settings.sound ? 'Sound on' : 'Sound off'}</button>
      <label className="flex items-center gap-2 text-night-soft">Speed
        <select value={settings.speed} onChange={(e) => onSettings({ speed: e.target.value as Speed })} className="min-h-10 rounded-md border border-night-line bg-night-raised px-2 text-white"><option value="slow">Slow</option><option value="normal">Normal</option><option value="fast">Fast</option></select>
      </label>
    </div>
  )
}

export function CallPanel({ call, busy, simulated, shown, settings, onSettings, onInterrupt, onTurn, onWhy, onClose }: Props) {
  const [text, setText] = useState('')
  const [language, setLanguage] = useState<'hi' | 'en'>('en')
  const [micMessage, setMicMessage] = useState('')
  const [stopListening, setStop] = useState<(() => void) | null>(null)
  const transcript = useRef<HTMLDivElement>(null)
  const open = call.waiting_for === 'wait_for_customer'
  const turns = call.turns.slice(0, shown)
  const settled = shown >= call.turns.length // the result is shown after the line that led to it
  const last = settled ? call.decisions.at(-1) : undefined
  const heard = settled && [...call.decisions].reverse().find((d) => d.extraction)?.extraction
  const thinking = open && busy && !simulated && settled

  useEffect(() => { transcript.current?.scrollTo({ top: transcript.current.scrollHeight, behavior: 'smooth' }) }, [shown, thinking])

  function send() {
    if (text.trim()) {
      onInterrupt(); onTurn('speech', text); setText('') }
  }
  function toggleMic() {
    if (stopListening) return stopListening()
    setMicMessage('')
    onInterrupt() // the microphone must not hear the agent's own voice
    const stop = listen(language, (said) => onTurn('speech', said), setMicMessage, () => setStop(null))
    setStop(() => stop)
  }

  return (
    <section aria-label="Current call" className="on-night flex flex-col rounded-xl bg-night p-4 text-white sm:p-5">
      <header className="flex items-center gap-3">
        <span aria-hidden="true" className={`grid size-12 shrink-0 place-items-center rounded-full text-lg font-semibold ${open ? 'bg-mint text-night' : 'bg-night-raised text-night-soft'}`}>{call.customer_name.split(' ').map((w) => w[0]).join('')}</span>
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-xl font-semibold leading-tight">{call.customer_name}</h2>
          <p className="text-sm text-night-soft">{open ? <>On the call, <Timer since={call.created_at} /></> : call.waiting_for === 'human_review' ? 'Waiting for a person to decide' : 'Call ended'}{call.waiting_id ? ', from the waiting list' : ''}</p>
        </div>
        <Wave live={open} />
        <button type="button" onClick={onClose} aria-label="Back to all customers" className="grid size-10 place-items-center rounded-md text-night-soft transition-colors hover:bg-night-raised hover:text-white"><Icon name="close" /></button>
      </header>

      <div ref={transcript} aria-live="polite" className="mt-4 flex max-h-[21rem] min-h-40 flex-col gap-2.5 overflow-y-auto pr-1" tabIndex={0} aria-label="Transcript" role="log">
        {turns.map((turn, i) => (
          <p key={i} className={`animate-arrive rounded-xl px-3.5 py-2 ${turn.speaker === 'agent' ? 'max-w-[88%] self-start rounded-tl-sm bg-night-raised' : 'max-w-[82%] self-end rounded-tr-sm bg-mint text-night'}`}>
            <span className="sr-only">{turn.speaker}: </span>
            {turn.kind === 'key' ? `Pressed ${turn.text}` : turn.kind === 'no_answer' ? 'No answer' : turn.text}
          </p>
        ))}
        {thinking && <p role="status" className="flex animate-arrive items-center gap-2 self-start rounded-xl rounded-tl-sm bg-night-raised px-3.5 py-2 text-night-soft"><Wave live />Thinking</p>}
      </div>

      <PlaybackControls settings={settings} onSettings={onSettings} />

      {heard && <Understood data={heard} />}
      {last && (
        <button type="button" onClick={() => onWhy(last)} className="mt-4 rounded-lg border border-night-line p-3 text-left transition-colors hover:border-mint">
          <span className="block font-medium leading-snug">{last.reason}</span>
          <span className="text-sm font-semibold text-mint">See why</span>
        </button>
      )}

      {open && !simulated && (
        <div className="mt-4 border-t border-night-line pt-4">
          <h3 className="mb-2 text-sm font-medium text-night-soft">You are the customer. Press a key or reply.</h3>
          <div className="grid grid-cols-3 gap-1.5" role="group" aria-label="Phone keypad">
            {KEYS.map((key) => (
              <button key={key} type="button" disabled={busy} onClick={() => { onInterrupt(); onTurn('key', key) }}
                className={`flex h-11 items-center justify-center gap-2 rounded-lg text-lg font-semibold transition-colors ${KEY_HINTS[key] ? 'bg-night-raised enabled:hover:bg-mint enabled:hover:text-night' : 'border border-night-line enabled:hover:bg-night-raised'}`}>
                {key}{KEY_HINTS[key] && <span className="text-sm font-medium">{KEY_HINTS[key]}</span>}
              </button>
            ))}
          </div>
          <div className="mt-3 flex items-end gap-2">
            <textarea id="reply" aria-label="Reply as the customer" rows={2} value={text} maxLength={500} onChange={(e) => setText(e.target.value)} placeholder="Type in English, हिंदी or Hinglish"
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
              className="min-w-0 flex-1 resize-none rounded-lg border border-night-soft/60 bg-night-raised px-3 py-2 placeholder:text-night-soft" />
            <button type="button" aria-label="Send reply" disabled={busy || !text.trim()} onClick={send} className="grid size-12 place-items-center rounded-lg bg-mint text-night"><Icon name="send" /></button>
            <button type="button" aria-label={stopListening ? 'Stop listening' : 'Speak the reply'} disabled={busy || !canListen} onClick={toggleMic} className={`grid size-12 place-items-center rounded-lg ${stopListening ? 'bg-coral text-night' : 'border border-mint text-mint'}`}><Icon name={stopListening ? 'stop' : 'mic'} /></button>
          </div>
          <p role="status" className="mt-1 text-sm text-amber empty:hidden">{stopListening ? 'Listening…' : micMessage || (!canListen ? 'This browser cannot listen. Use Chrome, or type the reply.' : '')}</p>
          <ul aria-label="Example replies" className="mt-3 flex flex-wrap gap-1.5">
            {EXAMPLES.map((example) => <li key={example}><button type="button" disabled={busy} onClick={() => onTurn('speech', example)} className="min-h-9 rounded-full border border-night-line px-3 py-1 text-left text-sm transition-colors enabled:hover:border-mint enabled:hover:text-mint">{example}</button></li>)}
          </ul>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <label className="flex min-h-10 items-center gap-2">Speak in
              <select value={language} onChange={(e) => setLanguage(e.target.value as 'hi' | 'en')} className="min-h-9 rounded-md border border-night-line bg-night-raised px-2"><option value="en">English</option><option value="hi">हिंदी</option></select>
            </label>
            <button type="button" disabled={busy} onClick={() => onTurn('no_answer')} className="min-h-10 font-medium text-mint underline underline-offset-4">No answer</button>
          </div>
        </div>
      )}
    </section>
  )
}
