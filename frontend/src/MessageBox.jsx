import { Check as Tick, Copy, Mail, MessageCircle } from 'lucide-react'
import { useState } from 'react'
import { api } from './api'
import { Button, Field, Problem, useApp } from './ui'

/** A written message: the owner checks it, then sends it on WhatsApp or by email. */
export default function MessageBox({ lead, draft, onSent, onEdit, rows = 5 }) {
  const { me } = useApp()
  const [message, setMessage] = useState(draft.text)
  const [opened, setOpened] = useState(false)
  const [copied, setCopied] = useState(false)
  const [askEmail, setAskEmail] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const keepChanges = () => {
    if (!message.trim() || message === draft.text) return
    onEdit?.(message)
    api(`/leads/${lead.id}/draft`, { method: 'PUT', body: { text: message } }).catch((e) => setError(e.message))
  }
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message)
      setCopied(true)
      setOpened(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setError('Could not copy. Please select the text and copy it yourself.')
    }
  }
  const sent = async () => {
    setBusy(true)
    setError('')
    try {
      onSent(await api(`/leads/${lead.id}/followup`, { method: 'POST', body: { message } }))
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  // Sends only after the owner confirms the address, then waits until Gmail has answered.
  const sendEmail = async () => {
    setBusy(true)
    setError('')
    try {
      let job = await api('/email/send', { method: 'POST', body: { messages: [{ lead_id: lead.id, text: message }] } })
      while (job.running) {
        await new Promise((resolve) => setTimeout(resolve, 700))
        job = (await api('/email')).job
      }
      if (!job.sent) throw new Error(job.error || `Gmail did not accept ${lead.email}. Check the address.`)
      onSent(await api(`/leads/${lead.id}`))
    } catch (e) {
      setError(e.message)
      setBusy(false)
      setAskEmail(false)
    }
  }

  return (
    <div className="space-y-3">
      <Field
        label={`Message for ${lead.name}`}
        rows={rows}
        maxLength={1500}
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        onBlur={keepChanges}
        hint={
          draft.changed
            ? 'You changed this message, and the customer details changed after that. Please check it again.'
            : draft.engine === 'gemini'
              ? 'Written by Gemini. You can change anything.'
              : 'Written from a Zappr template. You can change anything.'
        }
      />
      {askEmail ? (
        <div className="space-y-3 rounded-lg bg-sand px-4 py-3">
          <p>Send this message to <strong className="font-medium break-all">{lead.email}</strong>?</p>
          <p className="text-sm text-soft">{me.reply_email ? `Their reply goes to ${me.reply_email}.` : 'Their reply goes to the Gmail that sends it. To change this, add your reply email in Settings.'}</p>
          <div className="flex flex-wrap gap-2">
            <Button busy={busy} disabled={!message.trim()} onClick={sendEmail}>
              <Mail size={16} /> {busy ? 'Sending...' : 'Send email'}
            </Button>
            <Button look="plain" disabled={busy} onClick={() => setAskEmail(false)}>Cancel</Button>
          </div>
        </div>
      ) : opened ? (
        <div className="flex flex-wrap items-center gap-3 rounded-lg bg-sand px-4 py-3">
          <p className="font-medium">Did you send it?</p>
          <Button busy={busy} onClick={sent}>Yes, I sent it</Button>
          <Button look="plain" onClick={() => setOpened(false)}>Not yet</Button>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <a
            href={`https://wa.me/${lead.phone}?text=${encodeURIComponent(message)}`}
            target="_blank"
            rel="noreferrer"
            onClick={() => setOpened(true)}
            className="inline-flex min-h-11 items-center gap-2 rounded-full bg-gold-light px-5 font-medium text-ink hover:bg-gold"
          >
            <MessageCircle size={18} /> Open in WhatsApp
          </a>
          {lead.email && (
            <Button look="line" disabled={!message.trim()} onClick={() => setAskEmail(true)}>
              <Mail size={16} /> Send by email
            </Button>
          )}
          <Button look="line" onClick={copy}>
            {copied ? <Tick size={16} /> : <Copy size={16} />} {copied ? 'Copied' : 'Copy'}
          </Button>
        </div>
      )}
      <Problem>{error}</Problem>
    </div>
  )
}
