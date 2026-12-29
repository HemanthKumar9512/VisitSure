import { useCallback, useEffect, useRef, useState } from 'react'
import type { CallDetail, Turn } from './api'
import { speak, stopSpeaking } from './voice'

export type Speed = 'slow' | 'normal' | 'fast'
export interface Settings { sound: boolean; speed: Speed }
const RATE: Record<Speed, number> = { slow: 0.8, normal: 1, fast: 1.5 }
const KEY = 'visitsure-playback'

export function useSettings(): [Settings, (change: Partial<Settings>) => void] {
  const [settings, set] = useState<Settings>(() => {
    try { return { sound: true, speed: 'normal', ...JSON.parse(localStorage.getItem(KEY) ?? '{}') } } catch { return { sound: true, speed: 'normal' } }
  })
  const update = useCallback((change: Partial<Settings>) => set((old) => {
    const next = { ...old, ...change }
    localStorage.setItem(KEY, JSON.stringify(next))
    return next
  }), [])
  return [settings, update]
}

/** What is read aloud. Notes in brackets, such as "(No answer.)", are shown but not spoken. */
function words(turn: Turn): string {
  if (turn.kind === 'key') return `Pressed ${turn.text}.`
  return turn.kind === 'no_answer' || turn.text.startsWith('(') ? '' : turn.text
}

/**
 * Shows a call line by line. Each line stays until it has been spoken, or for its reading time when sound is off.
 * `onHeard` runs when every line so far is finished, and only then does a simulation move on.
 */
export function usePlayback(call: CallDetail | null, simulated: boolean, settings: Settings, onHeard: (callId: string, lines: number) => void, onNoVoice: () => void) {
  const [shown, setShown] = useState(0)
  const latest = useRef({ call, simulated, settings, onHeard, onNoVoice })
  latest.current = { call, simulated, settings, onHeard, onNoVoice }
  const progress = useRef({ id: '', lines: 0, playing: false, token: 0 })
  const wake = useRef<() => void>(() => undefined)

  const skip = useCallback(() => { stopSpeaking(); wake.current() }, [])

  useEffect(() => {
    const p = progress.current
    if (!call) { if (p.id) { p.token++; p.id = ''; p.playing = false; skip() } return }
    if (p.id !== call.call_id) {
      skip()
      const history = !simulated && call.waiting_for !== 'wait_for_customer' // an old call is shown at once
      Object.assign(p, { id: call.call_id, lines: history ? call.turns.length : 0, playing: false, token: p.token + 1 })
      setShown(p.lines)
    }
    // A person who answers in the middle of a sentence interrupts the agent, as on a real phone.
    if (!simulated && p.playing && call.turns.length > p.lines + 1) { p.lines = Math.max(p.lines, call.turns.length - 2); skip() }
    if (!p.playing && p.lines < call.turns.length) void play()
  }, [call, simulated, skip])

  useEffect(() => { if (!settings.sound) stopSpeaking() }, [settings.sound])
  useEffect(() => () => { progress.current.token++; stopSpeaking() }, [])

  async function play() {
    const p = progress.current
    const token = p.token
    p.playing = true
    while (token === p.token) {
      const { call: now, simulated: script, settings: s } = latest.current
      const turn = now?.call_id === p.id ? now.turns[p.lines] : undefined
      if (!turn) break
      setShown(p.lines + 1)
      const text = words(turn)
      const own = !script && turn.speaker === 'customer' // the person just said or typed this
      if (text && !own) {
        const reading = (900 + text.length * 48) / RATE[s.speed]
        const spoken = s.sound && await speak(text, turn.speaker, RATE[s.speed])
        if (s.sound && !spoken) latest.current.onNoVoice()
        if (!spoken && script) await wait(reading)
        else if (script) await wait(350)
      } else if (script) await wait(1200 / RATE[s.speed])
      if (token !== p.token) return
      p.lines = Math.max(p.lines + 1, 0)
    }
    if (token !== p.token) return
    p.playing = false
    latest.current.onHeard(p.id, p.lines)
  }

  const wait = (ms: number) => new Promise<void>((done) => {
    const id = window.setTimeout(done, ms)
    wake.current = () => { window.clearTimeout(id); done() }
  })

  return { shown, skip }
}
