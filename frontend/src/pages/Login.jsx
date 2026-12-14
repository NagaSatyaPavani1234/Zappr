import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { api, session } from '../api'
import { forEditing, FormEditor, forSaving } from '../CustomForm'
import { Wordmark, ZMark } from '../Logo'
import { Button, Check, Field, itemWords, Problem, useLoad } from '../ui'

const CHIP = 'inline-flex min-h-10 items-center rounded-full border border-gold/70 bg-paper px-4 text-maroon hover:bg-sand'

export default function Login({ register = false }) {
  const navigate = useNavigate()
  const options = useLoad('/options')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [category, setCategory] = useState('')
  const [questions, setQuestions] = useState([])
  if (session.token && !busy) return <Navigate to="/" replace />

  const enter = async (path, body) => {
    setError('')
    setBusy(true)
    try {
      const { token } = await api(path, { method: 'POST', body })
      session.start(token)
      navigate('/')
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  const submit = (event) => {
    event.preventDefault()
    const form = Object.fromEntries(new FormData(event.currentTarget))
    enter(register ? '/auth/register' : '/auth/login', register ? { ...form, sample_data: form.sample_data === 'on', form_fields: forSaving(questions) } : form)
  }

  return (
    <main className="grid min-h-dvh lg:grid-cols-2">
      <div className="flex flex-col items-center justify-center bg-sand/50 px-6 py-10 text-center">
        <ZMark className="h-28 sm:h-36 lg:h-56" weight={5} draw />
        <Wordmark className="mt-6 text-3xl lg:mt-10 lg:text-5xl" />
        <p className="mt-5 max-w-sm text-soft lg:text-lg">Know who to call back, what to offer them, and what to say.</p>
        <p className="mt-3 max-w-sm text-soft max-lg:hidden">For boutiques, jewellers, salons, electronics, furniture, cosmetics, footwear and any other small business.</p>
      </div>

      <div className="flex items-center justify-center px-6 py-10">
        <div className="w-full max-w-md">
          <nav className="mb-8 grid grid-cols-2 rounded-full border border-line bg-paper p-1">
            {[['/login', 'Log in', !register], ['/register', 'Register your business', register]].map(([to, label, active]) => (
              <Link
                key={to}
                to={to}
                aria-current={active ? 'page' : undefined}
                onClick={() => setError('')}
                className={`flex min-h-11 items-center justify-center rounded-full px-2 text-center font-medium ${active ? 'bg-maroon text-cream' : 'text-maroon hover:bg-sand'}`}
              >
                {label}
              </Link>
            ))}
          </nav>
          <h1 className="text-3xl">{register ? 'Start with your business' : 'Welcome back'}</h1>
          {register && <p className="mt-1 text-soft">Every business gets its own customers, products, messages and QR code. Nobody else can see them.</p>}
          <form key={String(register)} onSubmit={submit} className="mt-6 space-y-4">
            {register && (
              <>
                <Field label="Business name" name="business_name" required minLength={2} maxLength={120} autoComplete="organization" />
                <fieldset>
                  <legend className="mb-2 text-sm font-medium">What kind of business is it?</legend>
                  <div className="flex flex-wrap gap-2">
                    {options.data?.categories.map((c) => (
                      <label key={c} className={`${CHIP} cursor-pointer has-checked:border-maroon has-checked:bg-maroon has-checked:text-cream has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-gold`}>
                        <input type="radio" name="category" value={c} required checked={category === c} onChange={() => { setCategory(c); setQuestions(forEditing(options.data.suggested_fields[c])) }} className="sr-only" />
                        {c}
                      </label>
                    ))}
                  </div>
                </fieldset>
                <Field label="Your name" name="owner_name" maxLength={80} autoComplete="name" />
              </>
            )}
            <Field label="Email" name="email" type="email" required autoComplete="email" hint={register ? "You log in with this, and customers' email replies come here" : undefined} />
            <Field
              label="Password"
              name="password"
              type="password"
              required
              minLength={register ? 8 : undefined}
              hint={register ? 'At least 8 characters' : undefined}
              autoComplete={register ? 'new-password' : 'current-password'}
            />
            {register && category && (
              <fieldset className="rounded-xl border border-line bg-paper p-4">
                <legend className="px-1 font-brand text-lg text-maroon">Your customer form</legend>
                <FormEditor fields={questions} onChange={setQuestions} />
                <p className="mt-3 text-sm text-soft">These are ideas for your type of business. Change them now or later in Settings. Your QR code opens this form.</p>
              </fieldset>
            )}
            {register && category !== 'Other' && <Check name="sample_data" label={`Add sample ${itemWords(category).many.toLowerCase()} and enquiries so I can try it`} defaultChecked />}
            <Problem>{error}</Problem>
            <Button type="submit" busy={busy} className="w-full">
              {busy ? 'Please wait...' : register ? 'Create account' : 'Log in'}
            </Button>
          </form>
          {options.data?.online_demo && (
            <p className="mt-4 text-sm text-soft">This is a trial website. Everything typed here is erased when it restarts, so please do not enter real customers' details.</p>
          )}
          {!register && options.data?.demos.length > 0 && (
            <section className="mt-8 border-t border-line pt-6">
              <h2 className="text-lg">Or open a demo shop</h2>
              <p className="text-sm text-soft">No email or password needed. Boutique opens Siri Boutique.</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {options.data.demos.map((c) => (
                  <button key={c} type="button" disabled={busy} onClick={() => enter('/auth/demo', { category: c })} className={`${CHIP} disabled:opacity-50`}>
                    {c}
                  </button>
                ))}
              </div>
            </section>
          )}
          <Link to="/admin" className="mt-6 inline-flex min-h-11 items-center font-medium text-maroon underline decoration-gold underline-offset-4">Zappr admin</Link>
        </div>
      </div>
    </main>
  )
}
