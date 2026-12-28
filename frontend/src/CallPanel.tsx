import { useEffect, useRef, useState } from 'react'
import type { CallDetail, Decision } from './api'
import { canListen, listen } from './voice'

interface Props {
  call: CallDetail; busy: boolean; simulated: boolean; speaking: boolean
  onSpeaking: (on: boolean) => void; onTurn: (type: string, value?: string) => void; onWhy: (decision: Decision) => void; onClose: () => void
}

const KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9']

export function CallPanel({ call, busy, simulated, speaking, onSpeaking, onTurn, onWhy, onClose }: Props) {
  const [text, setText] = useState('')
  const [language, setLanguage] = useState<'hi' | 'en'>('en')
  const [micMessage, setMicMessage] = useState('')
  const [stopListening, setStop] = useState<(() => void) | null>(null)
  const transcript = useRef<HTMLDivElement>(null)
  const open = call.waiting_for === 'wait_for_customer'
  const last = call.decisions.at(-1)

  useEffect(() => { transcript.current?.scrollTo({ top: transcript.current.scrollHeight }) }, [call.turns.length])

  function send() {
    if (text.trim()) { onTurn('speech', text); setText('') }
  }
  function toggleMic() {
    if (stopListening) return stopListening()
    setMicMessage('')
    setStop(() => listen(language, (heard) => onTurn('speech', heard), setMicMessage, () => setStop(null)))
  }

  return (
    <section aria-label="Current call" className="flex flex-col rounded-lg bg-panel p-4 sm:p-6">
      <header className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold leading-tight">{call.customer_name}</h2>
          <p className="text-sm text-soft">{open ? 'On the call' : call.waiting_for === 'human_review' ? 'Waiting for a person to decide' : 'Call ended'}{call.waiting_id ? ', from the waiting list' : ''}</p>
        </div>
        <button type="button" onClick={onClose} className="min-h-10 rounded px-2 text-sm font-medium text-accent underline underline-offset-4">All customers</button>
      </header>

      <div ref={transcript} aria-live="polite" className="mt-4 flex max-h-96 min-h-40 flex-col gap-3 overflow-y-auto pr-1" tabIndex={0} aria-label="Transcript">
        {call.turns.map((turn, i) => (
          <p key={i} className={turn.speaker === 'agent' ? 'max-w-[90%] self-start' : 'max-w-[85%] self-end rounded-md bg-accent-soft px-3 py-2'}>
            <span className="block text-xs font-semibold text-soft">{turn.speaker === 'agent' ? 'Agent' : 'Customer'}</span>
            {turn.kind === 'key' ? `Pressed ${turn.text}` : turn.kind === 'no_answer' ? 'No answer' : turn.text}
          </p>
        ))}
      </div>

      {last && (
        <button type="button" onClick={() => onWhy(last)} className="mt-4 rounded-md border border-line p-3 text-left hover:border-accent">
          <span className="block text-xs font-semibold text-soft">Latest decision</span>{last.reason}
          <span className="block text-sm font-medium text-accent">See why</span>
        </button>
      )}

      {open && !simulated && (
        <div className="mt-4 border-t border-line pt-4">
          <div className="grid grid-cols-[auto_1fr] gap-4">
            <div className="grid grid-cols-3 gap-1.5" role="group" aria-label="Phone keypad">
              {KEYS.map((key) => (
                <button key={key} type="button" disabled={busy} onClick={() => onTurn('key', key)}
                  className="size-11 rounded border border-line text-lg font-semibold hover:border-accent hover:bg-accent-soft">{key}</button>
              ))}
            </div>
            <div className="flex min-w-0 flex-col gap-2">
              <label className="text-sm font-medium" htmlFor="reply">Reply as the customer</label>
              <textarea id="reply" rows={2} value={text} maxLength={500} onChange={(e) => setText(e.target.value)} placeholder="English, हिंदी or Hinglish"
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
                className="w-full resize-none rounded border border-soft/60 px-3 py-2 placeholder:text-soft" />
              <button type="button" disabled={busy || !text.trim()} onClick={send} className="min-h-10 rounded bg-accent px-3 font-semibold text-white">{busy ? 'Thinking…' : 'Send reply'}</button>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
            <button type="button" disabled={busy || !canListen} onClick={toggleMic} className={`min-h-10 rounded border px-3 font-semibold ${stopListening ? 'border-danger text-danger' : 'border-accent text-accent'}`}>{stopListening ? 'Stop listening' : 'Speak'}</button>
            <select aria-label="Speech language" value={language} onChange={(e) => setLanguage(e.target.value as 'hi' | 'en')} className="min-h-10 rounded border border-line bg-panel px-2">
              <option value="en">English</option><option value="hi">हिंदी</option>
            </select>
            <button type="button" disabled={busy} onClick={() => onTurn('no_answer')} className="min-h-10 rounded border border-line px-3 font-medium">No answer</button>
            <label className="flex min-h-10 items-center gap-2"><input type="checkbox" checked={speaking} onChange={(e) => onSpeaking(e.target.checked)} className="size-4 accent-accent" />Read replies aloud</label>
          </div>
          <p role="status" className="mt-1 text-sm text-warn">{micMessage || (!canListen ? 'This browser cannot listen. Use Chrome, or type the reply.' : '')}</p>
        </div>
      )}
    </section>
  )
}
