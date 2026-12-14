import { Mail, Send, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api'
import EmailAll from '../EmailAll'
import LeadPanel from '../LeadPanel'
import MessageBox from '../MessageBox'
import SendAll from '../SendAll'
import { Button, Loading, PageTitle, Priority, Problem, reasonText, useApp, useLoad } from '../ui'

const STEP = 10

function dueText(lead) {
  const days = lead.days_to_due
  if (!lead.follow_up_count) return 'Not contacted yet'
  if (days > 0) return 'Follow-up due tomorrow'
  if (days === 0) return 'Follow-up due today'
  return `Follow-up is ${-days} day${days === -1 ? '' : 's'} late`
}

export default function FollowUps() {
  const { options } = useApp()
  const { data, error, reload, setData } = useLoad('/followups')
  const [language, setLanguage] = useState('')
  const [problem, setProblem] = useState('')
  const [shown, setShown] = useState(STEP)
  const [openId, setOpenId] = useState(null)
  const [sending, setSending] = useState(null)
  const [emailing, setEmailing] = useState(null)
  const running = data?.job?.running

  // While messages are being written, look for new ones every 2 seconds.
  useEffect(() => {
    if (!running) return
    const timer = setInterval(reload, 2000)
    return () => clearInterval(timer)
  }, [running, reload])

  const writeAll = async () => {
    setProblem('')
    try {
      await api('/followups/write', { method: 'POST', body: { language } })
      await reload()
    } catch (e) {
      setProblem(e.message)
    }
  }

  // Send all and Email all must use the owner's own changes.
  const keepEdit = (id, text) =>
    setData({ ...data, items: data.items.map((i) => (i.id === id ? { ...i, draft: { ...i.draft, text, edited: true } } : i)) })

  if (error && !data) return <Problem>{error}</Problem>
  if (!data) return <Loading />
  const { items, job } = data
  const ready = items.filter((i) => i.draft).length
  const withEmail = items.filter((i) => i.draft && i.email).length
  const now = items.filter((i) => i.days_to_due <= 0).length

  return (
    <>
      <PageTitle
        title="Follow-ups"
        text={items.length ? `${now} customers are due now and ${items.length - now} are due tomorrow. Write every message with one click, check each one, then send it on WhatsApp or by email.` : 'Nobody is due today or tomorrow. Well done!'}
      >
        {items.length > 0 && (
          <>
            <select aria-label="Language" className="input w-auto" value={language} onChange={(e) => setLanguage(e.target.value)} disabled={running}>
              <option value="">Each customer's language</option>
              {options.languages.map((l) => <option key={l} value={l}>All in {l}</option>)}
            </select>
            <Button look={ready && !running ? 'line' : 'main'} onClick={writeAll} busy={running}>
              <Sparkles size={16} /> {running ? `Writing ${job.done} of ${job.total}...` : ready ? 'Write all again' : `Write all follow-ups (${items.length})`}
            </Button>
            {ready > 0 && !running && (
              <>
                <Button onClick={() => setSending(items.filter((i) => i.draft))}>
                  <Send size={16} /> WhatsApp all ({ready})
                </Button>
                <Button onClick={() => setEmailing(items.filter((i) => i.draft))}>
                  <Mail size={16} /> Email all ({withEmail})
                </Button>
              </>
            )}
          </>
        )}
      </PageTitle>

      <div className="mb-4 space-y-3">
        <Problem>{problem || error}</Problem>
        {items.length > 0 && (
          <p role="status" className="text-soft">
            {ready} of {items.length} messages are ready.
            {!running && job?.templates > 0 && ` Gemini was busy for ${job.templates} of them, so Zappr used its own templates.`}
            {ready > 0 && !running && ' Messages you changed yourself are kept when you write again.'}
          </p>
        )}
      </div>

      <ul className="space-y-4">
        {items.slice(0, shown).map((lead) => (
          <li key={lead.id} className="grid gap-5 rounded-xl border border-line bg-paper p-5 lg:grid-cols-[1fr_1.6fr]">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <button type="button" onClick={() => setOpenId(lead.id)} className="text-left text-lg font-medium underline decoration-gold underline-offset-4 hover:text-maroon">
                  {lead.name}
                </button>
                <Priority level={lead.recovery.priority} />
              </div>
              <p>{[lead.product_name, ...lead.other_products.split('\n')].filter(Boolean).join(', ')}</p>
              <p className="text-soft">{[reasonText(lead), dueText(lead)].join(', ')}</p>
              <p className="mt-3">{lead.action.title}</p>
            </div>
            {lead.draft ? (
              <MessageBox key={lead.draft.written_at + lead.draft.language} lead={lead} draft={lead.draft} onSent={reload} onEdit={(text) => keepEdit(lead.id, text)} rows={4} />
            ) : (
              <p className="self-center text-soft">{running ? 'Writing...' : 'No message yet. Click the button above to write them all.'}</p>
            )}
          </li>
        ))}
      </ul>
      {items.length > shown && (
        <div className="mt-6 text-center">
          <Button look="line" onClick={() => setShown(shown + STEP)}>Show more ({items.length - shown} left)</Button>
        </div>
      )}

      {sending && (
        <SendAll
          leads={sending}
          onClose={() => {
            setSending(null)
            reload()
          }}
        />
      )}
      {emailing && (
        <EmailAll
          leads={emailing}
          onClose={() => {
            setEmailing(null)
            reload()
          }}
        />
      )}
      {openId && (
        <LeadPanel
          key={openId}
          id={openId}
          onClose={() => {
            setOpenId(null)
            reload()
          }}
        />
      )}
    </>
  )
}
