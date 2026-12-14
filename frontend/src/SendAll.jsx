import { MessageCircle } from 'lucide-react'
import { useRef, useState } from 'react'
import { api, showPhone } from './api'
import { Button, Field, Panel, Problem, ScoreLine } from './ui'

const TEST_KEY = 'zappr-test-number'

/** "90000 00001" -> "919000000001". Empty when it is not an Indian mobile number. */
function cleanNumber(text) {
  const digits = text.replace(/\D/g, '').replace(/^0+/, '')
  const full = digits.length === 10 ? `91${digits}` : digits
  return /^91[6-9]\d{9}$/.test(full) ? full : ''
}

/**
 * Goes through every written message, one customer at a time.
 * Each click opens that customer's own WhatsApp chat with the message filled in. The owner presses send there.
 */
export default function SendAll({ leads, onClose }) {
  const [queue, setQueue] = useState(null) // null = not started
  const [index, setIndex] = useState(0)
  const [message, setMessage] = useState('')
  const [opened, setOpened] = useState(false)
  const [testText, setTestText] = useState(() => localStorage.getItem(TEST_KEY) ?? '')
  const [sent, setSent] = useState(0)
  const [notSaved, setNotSaved] = useState([])
  const [error, setError] = useState('')
  const saving = useRef([])

  const withNumber = leads.filter((l) => l.phone)
  const samples = leads.filter((l) => !l.phone && l.is_sample)
  const missing = leads.length - withNumber.length - samples.length
  const testNumber = cleanNumber(testText)
  const total = withNumber.length + (testNumber ? samples.length : 0)

  const start = () => {
    if (testText.trim() && !testNumber) return setError('Please enter a 10-digit mobile number.')
    localStorage.setItem(TEST_KEY, testText.trim())
    const list = [...withNumber, ...(testNumber ? samples.map((l) => ({ ...l, testNumber })) : [])]
    setError('')
    setQueue(list)
    setMessage(list[0].draft.text)
  }

  const open = (lead, text) => {
    // The same tab is used again for every customer, where the browser allows it.
    const tab = window.open(`https://wa.me/${lead.phone || lead.testNumber}?text=${encodeURIComponent(text)}`, 'zappr-whatsapp')
    if (!tab) setError('Your browser blocked the WhatsApp tab. Allow pop-ups for this page, then try again.')
    else setError('')
    return Boolean(tab)
  }

  const moveTo = (next, isOpen) => {
    setIndex(next)
    setMessage(queue[next]?.draft.text ?? '')
    setOpened(isOpen)
  }

  const markSent = () => {
    const lead = queue[index]
    setSent((n) => n + 1)
    saving.current.push(
      api(`/leads/${lead.id}/followup`, { method: 'POST', body: { message } }).catch(() => setNotSaved((names) => [...names, lead.name])),
    )
  }

  // Open the next chat first: browsers only allow a new tab directly after a click.
  const sentAndNext = () => {
    const next = queue[index + 1]
    const isOpen = next ? open(next, next.draft.text) : false
    markSent()
    moveTo(index + 1, isOpen)
  }

  const close = async () => {
    await Promise.all(saving.current)
    onClose()
  }

  const lead = queue?.[index]
  const next = queue?.[index + 1]

  return (
    <Panel center title="WhatsApp all follow-ups" onClose={close}>
      {!queue && (
        <div className="space-y-5">
          <p>Zappr opens each customer's WhatsApp chat with the message filled in. You press send in WhatsApp, come back here, and one click opens the next customer.</p>
          <ul className="space-y-1">
            <li>{withNumber.length} {withNumber.length === 1 ? 'customer has' : 'customers have'} a phone number.</li>
            {samples.length > 0 && <li>{samples.length} sample customers have no phone number.</li>}
            {missing > 0 && <li>{missing} other customers have no phone number and will be skipped. Add it on their page.</li>}
          </ul>
          {samples.length > 0 && (
            <Field
              label="Test number for sample customers (optional)"
              type="tel"
              inputMode="tel"
              maxLength={20}
              value={testText}
              onChange={(e) => setTestText(e.target.value)}
              placeholder="10-digit number"
              hint="Use your own or a teammate's number. All sample messages open in that chat. Leave it empty to skip them."
            />
          )}
          <Problem>{error}</Problem>
          <Button onClick={start} disabled={!total && !testText.trim()}>
            {total ? `Start with ${total} ${total === 1 ? 'customer' : 'customers'}` : 'Start'}
          </Button>
        </div>
      )}

      {lead && (
        <div className="space-y-5">
          <div>
            <p className="text-soft">Customer {index + 1} of {queue.length}</p>
            <ScoreLine value={index} max={queue.length} />
          </div>
          <div>
            <p className="font-brand text-2xl text-maroon">{lead.name}</p>
            <p className="text-soft">
              {showPhone(lead.phone || lead.testNumber)}
              {!lead.phone && ' (your test number)'}
            </p>
          </div>
          <Field label="Message" rows={5} maxLength={1500} value={message} onChange={(e) => setMessage(e.target.value)} />
          <Problem>{error}</Problem>
          {opened ? (
            <div className="space-y-3 rounded-lg bg-sand p-4">
              <p className="font-medium">Did you press send in WhatsApp?</p>
              <div className="flex flex-wrap gap-2">
                <Button onClick={sentAndNext}>{next ? `Sent, open ${next.name}` : 'Sent, finish'}</Button>
                <Button look="line" onClick={() => open(lead, message)}>Open again</Button>
                <Button look="plain" onClick={() => moveTo(index + 1, false)}>Not sent, skip</Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Button look="gold" disabled={!message.trim()} onClick={() => setOpened(open(lead, message))}>
                <MessageCircle size={18} /> Send to {lead.name}
              </Button>
              <Button look="plain" onClick={() => moveTo(index + 1, false)}>Skip</Button>
            </div>
          )}
        </div>
      )}

      {queue && !lead && (
        <div role="status" className="space-y-4">
          <p className="font-brand text-2xl text-maroon">{sent} sent, {queue.length - sent} skipped</p>
          <p className="text-soft">Customers you messaged are due again in 3 days. When one of them buys, change the status to Purchased.</p>
          {notSaved.length > 0 && <Problem>Zappr could not save the follow-up for {notSaved.join(', ')}. Mark it on their page.</Problem>}
          <Button onClick={close}>Done</Button>
        </div>
      )}
    </Panel>
  )
}
