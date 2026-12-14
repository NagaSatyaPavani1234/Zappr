import { useState } from 'react'
import { api } from '../api'
import { forEditing, FormEditor, forSaving } from '../CustomForm'
import EmailSetup from '../EmailSetup'
import { Button, Card, Field, PageTitle, Problem, useApp, useLoad } from '../ui'

export default function Settings() {
  const { me, reloadMe } = useApp()
  const [error, setError] = useState('')
  const [done, setDone] = useState('')
  const [confirm, setConfirm] = useState(false)

  const run = async (task, message) => {
    setError('')
    setDone('')
    try {
      await task()
      await reloadMe()
      setDone(message)
    } catch (e) {
      setError(e.message)
    }
  }
  const save = (event) => {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    run(() => api('/me', { method: 'PUT', body }), 'Saved.')
  }
  const { gemini } = me

  return (
    <>
      <PageTitle title="Settings" />
      <div className="max-w-2xl space-y-6">
        <Card title="Your business">
          <form onSubmit={save} className="space-y-4">
            <Field label="Business name" name="name" defaultValue={me.name} required minLength={2} maxLength={120} hint={`Type: ${me.category}`} />
            <Field label="Your name" name="owner_name" defaultValue={me.owner_name} maxLength={80} />
            <Field label="Email for customer replies" name="reply_email" type="email" defaultValue={me.reply_email} maxLength={200} hint="When a customer replies to your email, the reply comes to this address" />
            <Field label="Delivery information" name="delivery_info" defaultValue={me.delivery_info} rows={2} maxLength={300} hint="Used when a customer has a delivery concern" />
            <div className="flex items-center gap-4">
              <Button type="submit">Save</Button>
              <span role="status">{done}</span>
            </div>
            <Problem>{error}</Problem>
          </form>
        </Card>

        <FormCard />

        <Card title="Gemini">
          <p>
            {gemini.working
              ? 'Connected. Gemini reads pasted messages and writes follow-ups.'
              : gemini.enabled
                ? `Not answering right now: ${gemini.error}. Zappr is using its own templates.`
                : 'No key added. Zappr is using its own templates, so everything still works.'}
          </p>
          {!gemini.enabled && (
            <p className="mt-2 text-soft">To connect it, open the file backend\.env, put your key after GEMINI_API_KEY= and start Zappr again.</p>
          )}
        </Card>

        <EmailCard />

        {me.sample_leads > 0 && (
          <Card title="Sample enquiries">
            <p>{me.sample_leads} enquiries are samples with made-up names. Remove them when you start using Zappr for real customers.</p>
            <div className="mt-4 flex flex-wrap gap-2">
              {confirm ? (
                <>
                  <Button
                    onClick={() => {
                      setConfirm(false)
                      run(() => api('/leads/sample', { method: 'DELETE' }), 'Sample enquiries removed.')
                    }}
                  >
                    Yes, remove {me.sample_leads}
                  </Button>
                  <Button look="line" onClick={() => setConfirm(false)}>Keep them</Button>
                </>
              ) : (
                <Button look="line" onClick={() => setConfirm(true)}>Remove sample enquiries</Button>
              )}
            </div>
          </Card>
        )}
      </div>
    </>
  )
}

function FormCard() {
  const { me, reloadMe } = useApp()
  const links = useLoad('/links')
  const [fields, setFields] = useState(() => forEditing(me.fields))
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState('')
  const [problem, setProblem] = useState('')
  const change = (next) => {
    setFields(next)
    setDone('')
  }
  const save = async (event) => {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    try {
      const saved = await api('/me/form', { method: 'PUT', body: { fields: forSaving(fields) } })
      setFields(forEditing(saved.fields))
      await reloadMe()
      setDone('Saved. Your QR code already opens the new form.')
    } catch (e) {
      setProblem(e.message)
    }
    setBusy(false)
  }
  return (
    <Card title="Your customer form">
      <form onSubmit={save} className="space-y-4">
        <FormEditor fields={fields} onChange={change} />
        <div className="flex flex-wrap items-center gap-4 border-t border-line pt-4">
          <Button type="submit" busy={busy}>{busy ? 'Saving...' : 'Save form'}</Button>
          {links.data && <a href={new URL(links.data.walk_in).pathname} target="_blank" rel="noreferrer" className="text-maroon underline decoration-gold underline-offset-4">See the form</a>}
          <span role="status">{done}</span>
        </div>
        <Problem>{problem}</Problem>
      </form>
    </Card>
  )
}

function EmailCard() {
  const { data, error } = useLoad('/email')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState('')
  const [problem, setProblem] = useState('')
  const test = async () => {
    setBusy(true)
    setResult('')
    setProblem('')
    try {
      await api('/email/test', { method: 'POST' })
      setResult(`Sent. Check the inbox of ${data.address}.`)
    } catch (e) {
      setProblem(e.message)
    }
    setBusy(false)
  }
  return (
    <Card title="Email">
      {data && !data.allowed && <p>{data.online ? 'Sending emails is switched off on this trial website.' : 'Emails can only be set up and sent on the computer that runs Zappr.'}</p>}
      {data?.allowed && !data.ready && <EmailSetup />}
      {data?.allowed && data.ready && (
        <div className="space-y-4">
          <p>Follow-up emails are sent from {data.address}. {data.left} are left for the next 24 hours.</p>
          <div className="flex flex-wrap items-center gap-4">
            <Button look="line" busy={busy} onClick={test}>{busy ? 'Sending...' : 'Send a test email to myself'}</Button>
            <span role="status">{result}</span>
          </div>
        </div>
      )}
      <Problem>{problem || error}</Problem>
    </Card>
  )
}
