import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, session } from '../api'
import AuthFrame, { RecoveryCode } from '../AuthFrame'
import { Button, Field, Loading, Problem, useLoad } from '../ui'

/** A new password, with the recovery code or with a code sent by email. */
export default function Forgot() {
  const navigate = useNavigate()
  const options = useLoad('/options')
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState(null)

  const run = async (task) => {
    setBusy(true)
    setError('')
    try {
      await task()
    } catch (e) {
      setError(e.message)
    }
    setBusy(false)
  }
  const sendCode = () => run(async () => {
    await api('/auth/forgot', { method: 'POST', body: { email } })
    setSent(true)
  })
  const save = (event) => {
    event.preventDefault()
    const { code, password } = Object.fromEntries(new FormData(event.currentTarget))
    run(async () => setDone(await api('/auth/reset', { method: 'POST', body: { email, code, password } })))
  }

  if (done)
    return (
      <AuthFrame>
        <h1 className="text-3xl">Password changed</h1>
        <p className="mt-2 mb-4 text-soft">Your old recovery code does not work any more. This is your new one.</p>
        <RecoveryCode code={done.recovery_code} onDone={() => { session.start(done.token); navigate('/') }} />
      </AuthFrame>
    )
  const byEmail = options.data?.reset_by_email
  return (
    <AuthFrame>
      <h1 className="text-3xl">Forgot password</h1>
      {options.error && <div className="mt-4"><Problem>{options.error}</Problem></div>}
      {!options.data && !options.error && <Loading />}
      {options.data && (
        <>
          <p className="mt-1 text-soft">
            {byEmail ? 'Use the recovery code you saved when you registered, or get a code by email.' : 'Use the recovery code you saved when you registered.'}
          </p>
          <form onSubmit={save} className="mt-6 space-y-4">
            <Field label="Email" type="email" required maxLength={200} autoComplete="email" value={email} onChange={(e) => { setEmail(e.target.value); setSent(false) }} />
            {byEmail && (
              <div>
                <Button look="line" busy={busy} disabled={!email.includes('@')} onClick={sendCode}>{sent ? 'Send it again' : 'Email me a code'}</Button>
                {sent && <p role="status" className="mt-2 text-sm text-soft">If this email has an account, a 6-digit code is on its way. Check Spam too. It works for 15 minutes.</p>}
              </div>
            )}
            <Field label={byEmail ? 'Recovery code or emailed code' : 'Recovery code'} name="code" required minLength={6} maxLength={30} autoComplete="one-time-code" autoCapitalize="characters" placeholder="ABCD-EFGH-JKMN" />
            <Field label="New password" name="password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" hint="At least 8 characters" />
            <Problem>{error}</Problem>
            <Button type="submit" busy={busy} className="w-full">{busy ? 'Please wait...' : 'Save new password'}</Button>
          </form>
          {options.data.online_demo && (
            <p className="mt-4 text-sm text-soft">This trial website erases accounts when it restarts. If your code does not work, please register again or open a demo shop.</p>
          )}
        </>
      )}
      <Link to="/login" className="mt-6 inline-flex min-h-11 items-center font-medium text-maroon underline decoration-gold underline-offset-4">Back to log in</Link>
    </AuthFrame>
  )
}
