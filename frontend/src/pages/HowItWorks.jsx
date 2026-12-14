import { Card, Loading, PageTitle, Problem, ScoreLine, useLoad } from '../ui'

const FACTORS = [
  ['Interest', 15, 'Just looking, this week or urgent'],
  ['When they need it', 15, 'A date that is near gets more points'],
  ['Can we solve it?', 15, 'Whether your stock, price or an answer can fix their problem'],
  ['Recent enquiry', 15, 'Newer enquiries get more points'],
  ['Budget', 10, 'How close their budget is to the price'],
  ['Stock and size', 10, 'Whether the product is available in what they asked for, like size M'],
  ['Follow-up needed', 10, 'Nobody has replied yet, or the last follow-up was 3 or more days ago'],
  ['Details given', 5, 'How many of your own form questions they answered'],
  ['Relationship', 5, 'Past orders and conversations'],
]
const RULES = [
  ['Price is above their budget', 'Suggest a cheaper in-stock product, or EMI if there is none'],
  ['Their size is not in stock', 'Suggest a similar product that has their size, or tell them when it is back'],
  ['Product is out of stock', 'Suggest a similar product that is available'],
  ['Delivery concern', 'Give clear delivery time and charges'],
  ['Needs more information', 'Share photos, price and details'],
  ['Nobody followed up', 'Contact the customer now'],
  ['No reply', 'Send one polite reminder'],
  ['Not interested', 'Stop messaging them'],
]
const percent = (n) => `${(n * 100).toFixed(1)}%`

export default function HowItWorks() {
  const { data, error } = useLoad('/model')
  return (
    <>
      <PageTitle title="How it works" text="The score and the next step come from our own rules. A trained model gives the chance to buy. Gemini only reads and writes messages." />
      <div className="grid items-start gap-6 *:min-w-0 lg:grid-cols-2">
        <Card title="Recovery score, out of 100">
          <ul className="space-y-4">
            {FACTORS.map(([name, points, why]) => (
              <li key={name} className="grid grid-cols-[1fr_7rem_2rem] items-center gap-4">
                <span>{name}<span className="block text-sm text-soft">{why}</span></span>
                <ScoreLine value={points} max={15} />
                <span className="text-right font-medium tabular-nums">{points}</span>
              </li>
            ))}
          </ul>
          <p className="mt-5 text-soft">When the customer did not tell us something, that factor gets half the points, and their page says what to ask.</p>
          <p className="mt-2 text-soft">70 or more is High, 45 to 69 is Medium, and below 45 is Low. The score says who to contact first. It does not promise a sale.</p>
        </Card>

        <Card title="Best next step">
          <dl className="divide-y divide-line">
            {RULES.map(([when, then]) => (
              <div key={when} className="grid gap-x-4 py-2.5 first:pt-0 sm:grid-cols-2">
                <dt className="text-soft">{when}</dt>
                <dd>{then}</dd>
              </div>
            ))}
          </dl>
        </Card>

        <Problem>{error}</Problem>
        {!data && !error && <Loading />}
        {data && <Model data={data} />}
      </div>
    </>
  )
}

function Model({ data }) {
  const used = data.models.find((m) => m.name === data.used)
  const top = data.factors.slice(0, 8)
  const [[rightNo, wrongYes], [wrongNo, rightYes]] = used.confusion
  return (
    <>
      <Card title="Chance to buy: how good is the model?">
        <p>
          <span className="font-brand text-5xl text-maroon">{percent(used.accuracy)}</span> <span className="text-lg">correct</span>
        </p>
        <p className="mt-2 text-soft">
          Tested on {data.test_rows} enquiries it had never seen, after learning from {data.train_rows.toLocaleString('en-IN')}. Always giving the most common answer would be {percent(data.baseline)} correct.
        </p>
        <p className="mt-2 text-soft">
          It was right for {rightYes} buyers and {rightNo} non-buyers. It was wrong {wrongYes + wrongNo} times.
        </p>
        <div className="mt-5 overflow-x-auto">
          <table className="w-full text-left">
            <thead className="text-sm text-soft">
              <tr>{['Model tried', 'Accuracy', 'AUC', 'Precision', 'Recall'].map((h) => <th key={h} className="border-b border-line py-2 pr-4 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-line tabular-nums">
              {data.models.map((m) => (
                <tr key={m.name} className={m.name === data.used ? 'font-medium text-maroon' : ''}>
                  <td className="py-2 pr-4">{m.name}</td>
                  <td className="pr-4">{percent(m.accuracy)}</td>
                  <td className="pr-4">{m.auc.toFixed(2)}</td>
                  <td className="pr-4">{percent(m.precision)}</td>
                  <td>{percent(m.recall)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-4 text-soft">We use {data.used} because it can also explain each answer.</p>
      </Card>

      <Card title="What matters most to the model">
        <ul className="space-y-3">
          {top.map((f) => (
            <li key={f.name} className="grid grid-cols-[1fr_7rem_3rem] items-center gap-4 sm:grid-cols-[1fr_10rem_3rem]">
              <span>{f.name}</span>
              <ScoreLine value={f.share} max={top[0].share} />
              <span className="text-right tabular-nums">{Math.round(f.share)}%</span>
            </li>
          ))}
        </ul>
        <p className="mt-5 text-soft">
          Trained on {data.rows.toLocaleString('en-IN')} synthetic enquiries made for this project, so treat the percentage as a guide. It learned from budget, price, interest, stock, delivery, source, past orders and follow-ups. Your own form questions count in the recovery score, because the model has never seen them. The reason for not buying is never used, because it is only known after the customer decides.
        </p>
      </Card>
    </>
  )
}
