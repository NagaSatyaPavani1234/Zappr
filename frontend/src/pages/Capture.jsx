import { Check as Tick, Copy, Printer, Sparkles, Upload } from 'lucide-react'
import QRCode from 'qrcode'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import LeadForm from '../LeadForm'
import LeadPanel from '../LeadPanel'
import { Wordmark, ZMark } from '../Logo'
import { Button, Card, Field, PageTitle, Panel, Problem, useApp, useLoad } from '../ui'

export default function Capture() {
  const links = useLoad('/links')
  const [openId, setOpenId] = useState(null)
  return (
    <>
      <div className="no-print">
        <PageTitle title="Add customers" text="Four ways to bring enquiries into Zappr, so no customer is forgotten." />
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <PasteMessage onSaved={setOpenId} />
          <CsvUpload />
          <WalkInQr links={links} />
          <InstagramLink links={links} />
        </div>
        {openId && <LeadPanel id={openId} onClose={() => setOpenId(null)} />}
      </div>
      {links.data && <Poster url={links.data.walk_in} />}
    </>
  )
}

const WANTED = {
  Boutique: 'cotton saree kavali, budget 2500', Jewellery: 'silver anklets kavali, budget 5000', Electronics: '5G phone kavali, budget 15000', Furniture: 'sofa kavali, budget 20000',
  Salon: 'party makeup kavali, budget 3000', Cosmetics: 'sunscreen kavali, budget 800', Footwear: 'running shoes kavali, budget 1500', Other: 'price details kavali, budget 2000',
}

function PasteMessage({ onSaved }) {
  const { me } = useApp()
  const [text, setText] = useState('')
  const [found, setFound] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const read = async () => {
    setBusy(true)
    setError('')
    try {
      setFound(await api('/extract', { method: 'POST', body: { text } }))
    } catch (e) {
      setError(e.message)
    }
    setBusy(false)
  }
  return (
    <Card title="Paste a WhatsApp or Instagram message">
      <Field
        label="Customer's message"
        rows={5}
        maxLength={4000}
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={`Hi, naa peru Lakshmi. Naaku ${WANTED[me.category]}. ${me.category === 'Salon' ? 'Home service undha?' : 'Vijayawada ki delivery undha?'}`}
        hint="English, Telugu or Hindi, also in English letters"
      />
      <div className="mt-4 space-y-3">
        <Button busy={busy} disabled={text.trim().length < 3} onClick={read}>
          <Sparkles size={16} /> {busy ? 'Reading...' : 'Fill the form for me'}
        </Button>
        <Problem>{error}</Problem>
      </div>
      {found && (
        <Panel title="Check the details" onClose={() => setFound(null)}>
          <p className="mb-5 text-soft">
            {found.engine === 'gemini' ? 'Gemini read this message.' : 'Zappr read this message with its own rules.'} Please check it before saving.
          </p>
          <LeadForm
            start={{ ...found.details, notes: text }}
            onCancel={() => setFound(null)}
            onSaved={(lead) => {
              setFound(null)
              setText('')
              onSaved(lead.id)
            }}
          />
        </Panel>
      )}
    </Card>
  )
}

function CsvUpload() {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  // Example rows that use this business's own products.
  const sample = async () => {
    try {
      const names = (await api('/products')).map((p) => [p.name, p.price])
      const pick = (n) => names[n % names.length] ?? ['My product', 1000]
      const cell = (value) => `"${String(value).replaceAll('"', '""')}"`
      const day = (ago) => new Date(Date.now() - ago * 864e5).toLocaleDateString('en-CA')
      const rows = [
        ['name', 'phone', 'email', 'product', 'budget', 'source', 'date', 'status', 'reason', 'interest', 'language', 'notes'],
        ['Priya (example)', '', '', pick(2)[0], Math.round(pick(2)[1] * 0.8), 'Instagram', day(4), 'Pending', 'High price', 'High', 'Telugu', 'Asked for a discount'],
        ['Ravi (example)', '', '', pick(1)[0], pick(1)[1], 'Walk-in', day(3), 'New', '', 'Medium', 'English', 'Wants it this week'],
        ['Sita (example)', '', '', pick(3)[0], pick(3)[1], 'WhatsApp', day(6), 'Contacted', 'Product unavailable', 'High', 'Hindi', ''],
      ]
      const link = document.createElement('a')
      link.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map((r) => r.map(cell).join(',')).join('\r\n')], { type: 'text/csv' }))
      link.download = 'sample-enquiries.csv'
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    } catch (e) {
      setError(e.message)
    }
  }
  const send = async (event) => {
    const file = event.target.files[0]
    event.target.value = ''
    if (!file) return
    setBusy(true)
    setError('')
    setResult(null)
    const body = new FormData()
    body.append('file', file)
    try {
      setResult(await api('/leads/csv', { method: 'POST', body }))
    } catch (e) {
      setError(e.message)
    }
    setBusy(false)
  }
  return (
    <Card title="Upload a CSV file">
      <p className="text-soft">
        Needs a <strong className="font-medium text-ink">name</strong> column. Phone, email, product, budget, source, date, status and reason are optional. The same phone number is never added twice.
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-4">
        <label className={`inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full bg-maroon px-5 font-medium text-cream hover:bg-wine has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-gold ${busy ? 'pointer-events-none opacity-50' : ''}`}>
          <Upload size={16} /> {busy ? 'Uploading...' : 'Choose CSV file'}
          <input type="file" accept=".csv,text/csv" className="sr-only" onChange={send} disabled={busy} />
        </label>
        <button type="button" onClick={sample} className="min-h-11 text-maroon underline decoration-gold underline-offset-4">Download a sample file</button>
      </div>
      <div className="mt-4">
        <Problem>{error}</Problem>
        {result && (
          <p role="status" className="rounded-lg bg-sand px-4 py-3">
            Added {result.added}.{result.merged > 0 && ` Joined ${result.merged} with existing customers.`}
            {result.skipped > 0 && ` Skipped ${result.skipped} without a name.`}{' '}
            <Link to="/enquiries" className="font-medium text-maroon underline underline-offset-4">See enquiries</Link>
          </p>
        )}
      </div>
    </Card>
  )
}

function useQr(url) {
  const [svg, setSvg] = useState('')
  useEffect(() => {
    if (url) QRCode.toString(url, { type: 'svg', margin: 1, color: { dark: '#5E1D1D', light: '#FFFDFA' } }).then(setSvg)
  }, [url])
  return svg && `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`
}

function CopyLink({ url }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      /* the link is shown, so it can be copied by hand */
    }
  }
  return (
    <div className="flex items-center gap-2">
      <input readOnly value={url} aria-label="Link" className="input min-w-0 grow" onFocus={(e) => e.target.select()} />
      <Button look="line" onClick={copy}>
        {copied ? <Tick size={16} /> : <Copy size={16} />} {copied ? 'Copied' : 'Copy'}
      </Button>
    </div>
  )
}

function WalkInQr({ links }) {
  const url = links.data?.walk_in
  const qr = useQr(url)
  return (
    <Card title="QR code for your shop">
      <Problem>{links.error}</Problem>
      <div className="flex flex-col gap-5 sm:flex-row">
        {qr && <img src={qr} alt="QR code that opens your customer form" className="size-44 shrink-0 rounded-lg border border-line" />}
        <div className="space-y-4">
          <p>Visitors scan it and fill a short form on their phone. They appear here as Walk-in.</p>
          {links.data && !links.data.online && <p className="text-sm text-soft">For now the phone must be on the same Wi-Fi as this computer.</p>}
          <div className="flex flex-wrap items-center gap-4">
            <Button onClick={() => window.print()}><Printer size={16} /> Print poster</Button>
            {url && <a href={new URL(url).pathname} target="_blank" rel="noreferrer" className="text-maroon underline decoration-gold underline-offset-4">Open the form</a>}
          </div>
        </div>
      </div>
    </Card>
  )
}

function InstagramLink({ links }) {
  return (
    <Card title="Link for your Instagram bio">
      <p className="mb-4">People who use this link are saved with the source Instagram.</p>
      {links.data && <CopyLink url={links.data.instagram} />}
      {links.data && !links.data.online && <p className="mt-3 text-sm text-soft">This link will work for everyone after Zappr is put online. Today it works on your Wi-Fi.</p>}
    </Card>
  )
}

/** Only visible on paper. */
function Poster({ url }) {
  const { me } = useApp()
  const qr = useQr(url)
  return (
    <div className="hidden text-center print:block">
      <h1 className="mt-10 text-5xl">{me.name}</h1>
      <p className="mt-6 text-2xl">Scan to tell us what you are looking for</p>
      {qr && <img src={qr} alt="" className="mx-auto my-10 size-[110mm]" />}
      <p className="text-xl">మీకు ఏం కావాలో చెప్పడానికి స్కాన్ చేయండి</p>
      <p className="mt-2 text-xl">अपनी पसंद बताने के लिए स्कैन करें</p>
      <div className="mt-14 flex items-center justify-center gap-3">
        <ZMark className="h-10" weight={8} />
        <Wordmark />
      </div>
    </div>
  )
}
