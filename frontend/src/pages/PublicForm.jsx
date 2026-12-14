import { useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { api, today } from '../api'
import { Questions } from '../CustomForm'
import { Wordmark, ZMark } from '../Logo'
import { Button, Check, Field, Loading, Problem, useLoad } from '../ui'

const TEXT = {
  English: {
    title: 'What are you looking for?', name: 'Your name', phone: 'WhatsApp number', email: 'Email (optional)', product: 'Product or service', choose: 'Choose one', other: 'Something else',
    budget: 'Your budget (₹)', city: 'City', delivery: 'I need delivery', message: 'Anything else?', send: 'Send', sending: 'Sending...',
    use: 'The shop will use your number and email only to reply to this enquiry.', thanks: 'Thank you!', after: 'We will message you soon.', again: 'Send another',
  },
  Telugu: {
    title: 'మీకు ఏం కావాలి?', name: 'మీ పేరు', phone: 'వాట్సాప్ నంబర్', email: 'ఈమెయిల్ (ఇవ్వకపోయినా పర్లేదు)', product: 'ప్రోడక్ట్ లేదా సర్వీస్', choose: 'ఒకటి ఎంచుకోండి', other: 'వేరేది',
    budget: 'మీ బడ్జెట్ (₹)', city: 'ఊరు', delivery: 'డెలివరీ కావాలి', message: 'ఇంకా ఏమైనా చెప్పాలా?', send: 'పంపండి', sending: 'పంపుతున్నాం...',
    use: 'మీ నంబర్‌ను, ఈమెయిల్‌ను ఈ ఎంక్వైరీకి రిప్లై ఇవ్వడానికి మాత్రమే వాడతారు.', thanks: 'ధన్యవాదాలు!', after: 'త్వరలో మీకు మెసేజ్ చేస్తాం.', again: 'ఇంకొకటి పంపండి',
  },
  Hindi: {
    title: 'आपको क्या चाहिए?', name: 'आपका नाम', phone: 'व्हाट्सऐप नंबर', email: 'ईमेल (ज़रूरी नहीं)', product: 'प्रोडक्ट या सर्विस', choose: 'एक चुनें', other: 'कुछ और',
    budget: 'आपका बजट (₹)', city: 'शहर', delivery: 'डिलीवरी चाहिए', message: 'और कुछ बताना है?', send: 'भेजें', sending: 'भेज रहे हैं...',
    use: 'आपका नंबर और ईमेल सिर्फ़ इस पूछताछ का जवाब देने के लिए इस्तेमाल होंगे।', thanks: 'धन्यवाद!', after: 'हम जल्द ही आपको मैसेज करेंगे।', again: 'एक और भेजें',
  },
}
const WHEN = {
  English: { date: 'Needed by', salon: 'Date you want', interest: 'How soon?', levels: ['Just looking', 'This week', 'Urgent'] },
  Telugu: { date: 'ఎప్పటికి కావాలి', salon: 'ఏ రోజు కావాలి', interest: 'ఎంత త్వరగా కావాలి?', levels: ['చూస్తున్నాను అంతే', 'ఈ వారంలో', 'అర్జెంట్'] },
  Hindi: { date: 'कब तक चाहिए', salon: 'किस दिन चाहिए', interest: 'कितनी जल्दी चाहिए?', levels: ['बस देख रहे हैं', 'इसी हफ़्ते', 'तुरंत'] },
}
const LEVELS = ['Low', 'Medium', 'High']
const HOME_SERVICE = { English: 'I need home service', Telugu: 'ఇంటి దగ్గర సర్వీస్ కావాలి', Hindi: 'होम सर्विस चाहिए' }
const SHORT = { English: 'English', Telugu: 'తెలుగు', Hindi: 'हिन्दी' }

/** The page a customer sees after scanning the QR code or tapping the Instagram link. */
export default function PublicForm() {
  const { slug } = useParams()
  const [params] = useSearchParams()
  const shop = useLoad(`/public/${slug}`)
  const [language, setLanguage] = useState('English')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const t = TEXT[language]
  const when = WHEN[language]

  const send = async (event) => {
    event.preventDefault()
    const form = Object.fromEntries(new FormData(event.currentTarget))
    const answers = {}
    for (const f of shop.data.fields) {
      answers[f.id] = form[`answer_${f.id}`]
      delete form[`answer_${f.id}`]
    }
    setBusy(true)
    setError('')
    try {
      await api(`/public/${slug}`, {
        method: 'POST',
        body: { ...form, budget: form.budget ? Number(form.budget) : null, needed_by: form.needed_by || null, answers, delivery_required: form.delivery_required === 'on', language, from_instagram: params.get('from') === 'instagram' },
      })
      setDone(true)
    } catch (e) {
      setError(e.message)
    }
    setBusy(false)
  }

  if (shop.error) return <main className="mx-auto max-w-md p-6"><Problem>{shop.error}</Problem></main>
  if (!shop.data) return <Loading />

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col px-5 py-6" lang={{ English: 'en', Telugu: 'te', Hindi: 'hi' }[language]}>
      <div className="flex justify-end gap-1">
        {Object.entries(SHORT).map(([key, label]) => (
          <button key={key} type="button" aria-pressed={language === key} onClick={() => setLanguage(key)} className={`min-h-11 rounded-full px-3 ${language === key ? 'bg-sand font-medium text-maroon' : 'text-soft'}`}>
            {label}
          </button>
        ))}
      </div>
      <p className="mt-6 text-soft">{shop.data.name}</p>
      {done ? (
        <div role="status" className="py-10">
          <h1 className="text-4xl">{t.thanks}</h1>
          <p className="mt-2 text-lg">{t.after}</p>
          <Button look="line" className="mt-8" onClick={() => setDone(false)}>{t.again}</Button>
        </div>
      ) : (
        <>
          <h1 className="text-3xl">{t.title}</h1>
          <form onSubmit={send} className="mt-6 space-y-4">
            <Field label={t.name} name="name" required minLength={2} maxLength={100} autoComplete="name" />
            <Field label={t.phone} name="phone" type="tel" inputMode="tel" required minLength={10} maxLength={25} autoComplete="tel" />
            {shop.data.products.length > 0 ? (
              <Field label={t.product} name="product_name" options={[['', t.choose], ...shop.data.products, [t.other, t.other]]} />
            ) : (
              <Field label={t.product} name="product_name" maxLength={160} />
            )}
            <div className="grid grid-cols-2 items-end gap-4">
              <Field label={t.budget} name="budget" type="number" min="1" inputMode="numeric" />
              <Field label={shop.data.category === 'Salon' ? when.salon : when.date} name="needed_by" type="date" min={today()} />
              <Field label={when.interest} name="interest" options={[['', t.choose], ...LEVELS.map((level, i) => [level, when.levels[i]])]} />
              <Questions fields={shop.data.fields} language={language} choose={t.choose} props={(f) => ({ name: `answer_${f.id}` })} />
              <Field label={t.city} name="city" maxLength={60} autoComplete="address-level2" />
            </div>
            <Field label={t.email} name="email" type="email" maxLength={200} autoComplete="email" />
            <Check label={shop.data.category === 'Salon' ? HOME_SERVICE[language] : t.delivery} name="delivery_required" />
            <Field label={t.message} name="message" rows={3} maxLength={500} />
            <Problem>{error}</Problem>
            <Button type="submit" busy={busy} className="w-full">{busy ? t.sending : t.send}</Button>
            <p className="text-sm text-soft">{t.use}</p>
          </form>
        </>
      )}
      <div className="mt-auto flex items-center justify-center gap-2 pt-10">
        <ZMark className="h-6" weight={10} />
        <Wordmark className="text-sm" />
      </div>
    </main>
  )
}
