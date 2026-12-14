import { Mail } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from './api'
import EmailSetup from './EmailSetup'
import { Button, Loading, Panel, Problem, ScoreLine, useLoad } from './ui'

/** The owner checks the list, confirms once, and Zappr sends each message from the shop's Gmail. */
export default function EmailAll({ leads, onClose }) {
  const { data, error, reload } = useLoad('/email')
  const [started, setStarted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const people = leads.filter((l) => l.email)
  const without = leads.length - people.length
  const job = data?.job
  const running = job?.running

  useEffect(() => {
    if (!running) return
    const timer = setInterval(reload, 1500)
    return () => clearInterval(timer)
  }, [running, reload])

  const send = async () => {
    setBusy(true)
    setProblem('')
    try {
      await api('/email/send', { method: 'POST', body: { messages: people.map((l) => ({ lead_id: l.id, text: l.draft.text })) } })
      await reload()
      setStarted(true)
    } catch (e) {
      setProblem(e.message)
    }
    setBusy(false)
  }
  const stop = () => api('/email/stop', { method: 'POST' }).then(reload).catch((e) => setProblem(e.message))

  let body
  if (!data) body = error ? null : <Loading />
  else if (running || (started && job)) {
    body = (
      <div className="space-y-4">
        <div role="status">
          <p className="font-brand text-2xl text-maroon">{running ? `Sending ${job.sent} of ${job.total}...` : `${job.sent} of ${job.total} emails sent`}</p>
          <ScoreLine value={job.sent} max={job.total} className="mt-2" />
        </div>
        {running ? (
          <>
            <p className="text-soft">Zappr waits a few seconds between emails so Gmail does not treat them as spam. You can close this box, and sending continues.</p>
            <Button look="line" onClick={stop} disabled={job.stop}>{job.stop ? 'Stopping...' : 'Stop'}</Button>
          </>
        ) : (
          <>
            <Problem>{job.error}</Problem>
            {job.skipped.length > 0 && <Problem>Not sent to {job.skipped.join(', ')}. Check their email address and status.</Problem>}
            {job.sent > 0 && <p className="text-soft">These customers are due again in 3 days. If an address does not exist, Gmail tells you in your inbox.</p>}
            <Button onClick={onClose}>Done</Button>
          </>
        )}
      </div>
    )
  } else if (!data.allowed) body = <p>{data.online ? 'Sending emails is switched off on this trial website. It works when Zappr runs on the shop\'s own computer.' : 'Emails can only be sent from the computer that runs Zappr. Open Zappr there to send them.'}</p>
  else if (!data.ready) body = <EmailSetup />
  else if (!people.length) body = <p>No written message is for a customer with an email address. If someone new has an email, close this box and click Write all again first. To add an email, open the customer and click Edit.</p>
  else {
    body = (
      <div className="space-y-5">
        <p>
          Zappr will send {people.length === 1 ? 'this email' : `these ${people.length} emails`} from <strong className="font-medium">{data.address}</strong>. Please check them first.
          {` Replies go to ${data.reply_to || `${data.address}. To change this, open Settings`}.`}
          {without > 0 && ` ${without} other customers have no email and are skipped.`}
        </p>
        <ul className="max-h-[45dvh] space-y-4 overflow-y-auto rounded-lg border border-line bg-paper p-4">
          {people.map((l) => (
            <li key={l.id}>
              <p className="font-medium">{l.name}</p>
              <p className="text-sm break-all text-soft">{l.email}</p>
              <p className="mt-1 whitespace-pre-line">{l.draft.text}</p>
            </li>
          ))}
        </ul>
        {people.length > data.left && <Problem>Only {data.left} emails are left for the next 24 hours. This limit keeps your Gmail safe.</Problem>}
        <div className="flex flex-wrap gap-2">
          <Button onClick={send} busy={busy} disabled={people.length > data.left}>
            <Mail size={16} /> Send {people.length} {people.length === 1 ? 'email' : 'emails'}
          </Button>
          <Button look="line" onClick={onClose}>Cancel</Button>
        </div>
      </div>
    )
  }

  return (
    <Panel center title="Email all follow-ups" onClose={onClose}>
      <div className="space-y-4">
        {body}
        <Problem>{problem || error}</Problem>
      </div>
    </Panel>
  )
}
