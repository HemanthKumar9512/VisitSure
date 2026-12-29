import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from 'react'
import { dayName, SLOT_LABEL, type Availability } from './api'

const BOX = 'mt-1 block min-h-12 w-full rounded-lg border border-soft/60 bg-panel px-3 text-ink'

export function Field({ label, hint, ...input }: { label: string; hint?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return <label className="block font-medium">{label}<input {...input} className={BOX} />{hint && <span className="mt-1 block text-sm font-normal text-soft">{hint}</span>}</label>
}

export function Select({ label, children, ...select }: { label: string; children: ReactNode } & SelectHTMLAttributes<HTMLSelectElement>) {
  return <label className="block font-medium">{label}<select {...select} className={BOX}>{children}</select></label>
}

export interface When { date: string; slot: string }

/** Days across the top, then the four slots of the chosen day with the number of places left. */
export function SlotPicker({ availability, value, onChange }: { availability: Availability; value: When; onChange: (when: When) => void }) {
  const free = availability.days.find((d) => d.date === value.date)?.free ?? {}
  return (
    <div className="grid gap-3">
      <div role="group" aria-label="Day" className="grid grid-cols-4 gap-1.5 sm:grid-cols-7">
        {availability.days.map((d) => {
          const left = Object.values(d.free).reduce((sum, n) => sum + n, 0)
          const [weekday, rest] = dayName(d.date).split(/,\s*/)
          return (
            <button key={d.date} type="button" disabled={!left} aria-pressed={d.date === value.date} onClick={() => onChange({ date: d.date, slot: '' })}
              className={`min-h-16 rounded-lg border px-1 py-1.5 leading-tight transition-colors ${d.date === value.date ? 'border-accent bg-accent text-white' : 'border-line bg-panel enabled:hover:border-accent'}`}>
              <span className="block text-sm">{weekday}</span><span className="block font-semibold">{rest}</span>{!left && <span className="block text-xs">Full</span>}
            </button>
          )
        })}
      </div>
      <div role="group" aria-label="Time" className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
        {availability.slots.map((slot) => {
          const chosen = slot === value.slot
          return (
            <button key={slot} type="button" disabled={!free[slot]} aria-pressed={chosen} onClick={() => onChange({ ...value, slot })}
              className={`min-h-16 rounded-lg border px-2 py-1.5 leading-tight transition-colors ${chosen ? 'border-accent bg-accent text-white' : 'border-line bg-panel enabled:hover:border-accent'}`}>
              <span className="block font-semibold">{SLOT_LABEL[slot]}</span>
              <span className={`block text-sm ${chosen ? '' : 'text-soft'}`}>{free[slot] ? `${free[slot]} ${free[slot] === 1 ? 'place' : 'places'} left` : 'Full'}</span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

export function Message({ text, bad }: { text: string; bad?: boolean }) {
  return <div role={bad ? 'alert' : 'status'}>{text && <p className={`rounded-lg px-4 py-3 font-medium ${bad ? 'bg-danger-soft text-danger' : 'bg-accent-soft text-accent'}`}>{text}</p>}</div>
}

export const PRIMARY = 'min-h-12 rounded-lg bg-accent px-5 font-semibold text-white transition-colors enabled:hover:bg-night'
export const SECONDARY = 'min-h-10 rounded-md border border-soft/60 px-3.5 font-semibold transition-colors enabled:hover:border-ink'
