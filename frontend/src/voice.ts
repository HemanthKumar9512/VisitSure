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

export function speak(text: string): void {
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = /[\u0900-\u097F]/.test(text) ? 'hi-IN' : 'en-IN'
  const voice = speechSynthesis.getVoices().find((v) => v.lang.replace('_', '-') === utterance.lang)
  if (voice) utterance.voice = voice
  speechSynthesis.cancel()
  speechSynthesis.speak(utterance)
}

export const stopSpeaking = () => speechSynthesis.cancel()
