// The browser's own speech tools. Chrome may send the recorded audio to an online service.
interface Recognition { lang: string; interimResults: boolean; start(): void; stop(): void
  onresult: ((e: { results: { [i: number]: { [i: number]: { transcript: string } } } }) => void) | null
  onerror: ((e: { error: string }) => void) | null; onend: (() => void) | null }

type RecognitionClass = new () => Recognition
const scope = window as unknown as { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass }
const RecognitionImpl = scope.SpeechRecognition ?? scope.webkitSpeechRecognition

export const canListen = RecognitionImpl !== undefined

export function listen(language: 'hi' | 'en', onText: (text: string) => void, onError: (message: string) => void, onEnd: () => void): () => void {
  const recognition = new RecognitionImpl!()
  recognition.lang = language === 'hi' ? 'hi-IN' : 'en-IN'
  recognition.interimResults = false
  recognition.onresult = (event) => onText(event.results[0][0].transcript)
  recognition.onerror = (event) => onError(event.error === 'not-allowed'
    ? 'Microphone access is blocked. Allow it in the browser, or type the reply.'
    : event.error === 'no-speech' ? 'Nothing was heard. Try again, or type the reply.' : 'Speech recognition failed. Type the reply instead.')
  recognition.onend = onEnd
  recognition.start()
  return () => recognition.stop()
}

export type Speaker = 'agent' | 'customer'
const synth = window.speechSynthesis as SpeechSynthesis | undefined
let run = 0 // each new speech or stop makes older ones give up
let current: SpeechSynthesisUtterance | null = null // Chrome loses the "end" event if nothing holds the utterance

export function stopSpeaking(): void {
  run++
  current = null
  synth?.cancel()
}

/** Chrome loads its voices late, so the first call waits for them. */
async function voices(): Promise<SpeechSynthesisVoice[]> {
  for (let i = 0; i < 15 && synth && !synth.getVoices().length; i++) await pause(100)
  return synth?.getVoices() ?? []
}

const pause = (ms: number) => new Promise((done) => setTimeout(done, ms))
const languageOf = (text: string) => (/[\u0900-\u097F]/.test(text) ? 'hi' : 'en')

async function voicesFor(language: string): Promise<SpeechSynthesisVoice[]> {
  const matching = (await voices()).filter((v) => v.lang.toLowerCase().startsWith(language))
  return matching.sort((a, b) => Number(b.lang.endsWith('IN')) - Number(a.lang.endsWith('IN')))
}

/** Chrome stops long speech after about 15 seconds, so a line is read in parts of a few sentences. */
function parts(text: string): string[] {
  const result: string[] = []
  for (const sentence of text.match(/[^.?!।]+[.?!।]*/g) ?? [text]) {
    const last = result.at(-1)
    if (last && last.length + sentence.length <= 110) result[result.length - 1] = last + sentence
    else result.push(sentence)
  }
  return result.map((part) => part.trim()).filter(Boolean)
}

/** Read one line and finish when it has really been spoken. Returns false if this browser has no voice for it. */
export async function speak(text: string, speaker: Speaker, rate: number): Promise<boolean> {
  stopSpeaking()
  const mine = run
  if (!synth) return false
  const available = await voicesFor(languageOf(text))
  if (!available.length || mine !== run) return available.length > 0
  // Agent and customer get different voices if there are two, and always a different pitch.
  const voice = speaker === 'agent' ? available[0] : available[1] ?? available[0]
  await pause(80) // Chrome sometimes drops speech that starts straight after a cancel
  for (const sentence of parts(text)) {
    if (mine !== run) continue
    await new Promise<void>((done) => {
      const utterance = new SpeechSynthesisUtterance(sentence)
      Object.assign(utterance, { voice, lang: voice.lang, rate, pitch: speaker === 'agent' ? 1 : 0.8, volume: 1 })
      const limit = setTimeout(done, 10000 + (sentence.length * 140) / rate) // never hang if the end event is lost
      utterance.onend = utterance.onerror = () => { clearTimeout(limit); done() }
      current = utterance
      synth.resume()
      synth.speak(current)
    })
  }
  return true
}
