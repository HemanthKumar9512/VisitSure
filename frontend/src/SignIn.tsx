import { useState, type FormEvent } from 'react'
import { auth, type Fields, type User } from './api'
import { Field, Message, PRIMARY, Select } from './Form'
import { Icon, type IconName } from './Icon'
import { Logo } from './Root'

const POINTS: { icon: IconName; text: string }[] = [
  { icon: 'calendar', text: 'Choose a day and a two-hour slot that suits you.' },
  { icon: 'person', text: 'Our team reviews every request and assigns a technician.' },
  { icon: 'phone', text: 'Our voice agent calls the day before, in English or Hindi.' },
]

export function SignIn({ problem, onDone }: { problem: string; onDone: (user: User) => void }) {
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState(problem)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = Object.fromEntries(new FormData(event.currentTarget)) as Fields
    setBusy(true); setError('')
    try { onDone(await (creating ? auth.signup(fields) : auth.login(fields))) } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  return (
    <main className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="on-night flex flex-col justify-between gap-10 bg-night p-6 text-white sm:p-10 lg:p-14">
        <Logo />
        <div>
          <h1 className="max-w-[14ch] text-[clamp(2.2rem,5vw,4.2rem)] font-semibold leading-[1.02] tracking-tight">Appliance repair that <span className="text-mint">turns up on time</span></h1>
          <ul className="mt-8 grid gap-4 text-lg text-night-soft max-lg:hidden">
            {POINTS.map((p) => <li key={p.icon} className="flex items-center gap-3"><Icon name={p.icon} className="size-6 text-mint" />{p.text}</li>)}
          </ul>
        </div>
        <p className="text-sm text-night-soft max-lg:hidden">This is a demonstration service. Please use made-up details.</p>
      </section>

      <section className="grid place-items-center p-6 sm:p-10">
        <form key={String(creating)} onSubmit={submit} className="grid w-full max-w-md gap-4">
          <h2 className="text-3xl font-semibold leading-tight">{creating ? 'Create your account' : 'Sign in'}</h2>
          <Message text={error} bad />
          {creating && <Field label="Name" name="name" autoComplete="name" required minLength={2} maxLength={80} />}
          <Field label="Email" name="email" type="email" autoComplete="email" required maxLength={200} />
          {creating && <>
            <Field label="Phone number" name="phone" type="tel" autoComplete="tel" required maxLength={20} hint="No real calls are made in this demonstration." />
            <Select label="Language for calls" name="language"><option value="en">English</option><option value="hi">हिंदी</option></Select>
          </>}
          <Field label="Password" name="password" type="password" autoComplete={creating ? 'new-password' : 'current-password'} required minLength={creating ? 8 : 1} maxLength={200} hint={creating ? 'At least 8 characters.' : undefined} />
          <button type="submit" disabled={busy} className={PRIMARY}>{busy ? 'Please wait…' : creating ? 'Create account' : 'Sign in'}</button>
          <p className="text-soft">{creating ? 'Already have an account?' : 'New customer?'}{' '}
            <button type="button" onClick={() => { setCreating(!creating); setError('') }} className="min-h-10 font-semibold text-accent underline underline-offset-4">{creating ? 'Sign in' : 'Create an account'}</button></p>
          <p className="text-sm text-soft lg:hidden">This is a demonstration service. Please use made-up details.</p>
        </form>
      </section>
    </main>
  )
}
