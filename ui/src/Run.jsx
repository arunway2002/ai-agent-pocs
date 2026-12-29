import { useState } from 'react'
import { post } from './api.js'

export const words = (text) => {
  const plain = String(text).replaceAll('_', ' ')
  return plain[0].toUpperCase() + plain.slice(1)
}

const AGENTS = {
  investigator: 'Calls MCP tools',
  librarian: 'Searches the documents',
  specialist: 'Answers narrow questions',
  analyst: 'Reasons and recommends',
  reviewer: 'Checks with rules',
}

export function Result({ run, onDecided }) {
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const { answer, details, by_rules: byRules, answers } = run.events.at(-1)

  async function decide(decision) {
    setSaving(true)
    try {
      onDecided(await post(`/runs/${run.id}/decision`, { decision, comment }))
    } catch (e) {
      setError(e.message)
      setSaving(false)
    }
  }

  return (
    <section className="card result" aria-live="polite">
      <small>Recommendation for {run.item_id}</small>
      <h3>{words(answer.decision)}</h3>
      <p>{answer.message}</p>
      {details?.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Account</th><th className="number">Difference (EUR)</th><th>Cause</th><th>Explanation</th><th>Source</th><th>Owner</th></tr></thead>
            <tbody>
              {details.map((d) => (
                <tr key={d.account}>
                  <td>{d.account} {d.name}</td>
                  <td className="number">{d.difference.toLocaleString('en-GB', { signDisplay: 'always' })} ({d.percent}%)</td>
                  <td>{words(d.cause)}</td><td>{d.explanation}</td><td>{d.source}</td><td>{d.owner}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <h4>Reasoning</h4>
      <ol>{answer.reasoning.map((step, i) => <li key={i}>{step}</li>)}</ol>
      {answer.sources?.length > 0 && <p>Sources: {answer.sources.join(', ')}</p>}
      <p className="note">
        {byRules ? 'The reviewer refused the model twice, so this result comes from fixed rules.'
          : answers > 1 ? 'The reviewer sent the first answer back. This is the corrected answer.'
            : 'The first answer passed the review.'}
      </p>
      {run.status === 'waiting' ? (
        <div className="decision">
          <label>Comment (optional)<input value={comment} maxLength={500} onChange={(e) => setComment(e.target.value)} /></label>
          <button className="primary" disabled={saving} onClick={() => decide('accepted')}>Accept</button>
          <button disabled={saving} onClick={() => decide('declined')}>Decline</button>
        </div>
      ) : (
        <p><strong>You {run.human_decision} this.</strong> {run.comment}</p>
      )}
      {error && <p role="alert" className="error">{error}</p>}
    </section>
  )
}

export function Steps({ events, running }) {
  return (
    <section className="card">
      <h3>What the agents did</h3>
      <ol className="steps" aria-live="polite">
        {events.filter((e) => e.agent !== 'result').map((e, i) => (
          <li key={i} className={e.problems?.length ? 'problem' : ''}>
            <div className="agent"><strong>{words(e.agent)}</strong><small>{AGENTS[e.agent]}</small></div>
            <div>
              <p>{e.text}</p>
              {e.problems?.length > 0 && <ul>{e.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
              {e.sections && <Sections sections={e.sections} />}
              {(e.arguments || e.result || e.answer) && (
                <details>
                  <summary>Data</summary>
                  <pre>{JSON.stringify({ arguments: e.arguments, result: e.result, answer: e.answer }, null, 2)}</pre>
                </details>
              )}
            </div>
          </li>
        ))}
      </ol>
      {running && <p className="note">The agents are working. A run takes about half a minute.</p>}
    </section>
  )
}

export function Sections({ sections }) {
  return (
    <ul className="sections">
      {sections.map((s) => (
        <li key={s.id}>
          <details><summary>{s.id} {s.title}</summary><p>{s.text}</p></details>
        </li>
      ))}
    </ul>
  )
}
