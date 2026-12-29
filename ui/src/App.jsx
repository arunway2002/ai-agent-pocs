import { useEffect, useState } from 'react'
import { get, post, runAgents } from './api.js'
import { Result, Sections, Steps, words } from './Run.jsx'

export default function App() {
  const [cases, setCases] = useState([])
  const [health, setHealth] = useState(null)
  const [page, setPage] = useState(null)
  const [error, setError] = useState('')
  const [running, setRunning] = useState(false)

  useEffect(() => {
    get('/use-cases').then((list) => {
      setCases(list)
      setPage(list[0].key)
    }).catch((e) => setError(`The server does not answer: ${e.message}`))
    get('/health').then(setHealth).catch(() => {})
  }, [])

  const current = cases.find((c) => c.key === page)
  return (
    <div className="layout">
      <nav>
        <h1>AI agents</h1>
        {cases.map((c) => (
          <button key={c.key} disabled={running} aria-current={page === c.key ? 'page' : undefined} onClick={() => setPage(c.key)}>
            {c.title}<small>{c.domain}</small>
          </button>
        ))}
        <button disabled={running} aria-current={page === 'history' ? 'page' : undefined} onClick={() => setPage('history')}>
          History<small>All runs and decisions</small>
        </button>
        {health && (
          <p className={health.ready ? 'model' : 'model bad'}>
            {health.ready ? `Local model: ${health.chat_model}` : health.problem}
          </p>
        )}
      </nav>
      <main>
        {error && <p role="alert" className="error">{error}</p>}
        {current && <Workspace key={current.key} useCase={current} running={running} setRunning={setRunning} />}
        {page === 'history' && <History cases={cases} />}
      </main>
    </div>
  )
}

function Workspace({ useCase, running, setRunning }) {
  const [item, setItem] = useState(useCase.items[0].id)
  const [events, setEvents] = useState([])
  const [run, setRun] = useState(null)
  const [error, setError] = useState('')

  async function start() {
    setRunning(true)
    setError('')
    setEvents([])
    setRun(null)
    let id
    let finished = false
    try {
      await runAgents(useCase.key, item, (event) => {
        if (event.agent === 'start') id = event.run_id
        else if (event.agent === 'error') setError(event.text)
        else {
          if (event.agent === 'result') finished = true
          setEvents((old) => [...old, event])
        }
      })
      if (finished) setRun(await get(`/runs/${id}`))
    } catch (e) {
      setError(e.message)
    } finally {
      setRunning(false)
    }
  }

  return (
    <>
      <header>
        <h2>{useCase.question}</h2>
        <p>Choose a {useCase.item_name.toLowerCase()}. The agents collect the facts, read the rules and recommend a decision. You decide.</p>
      </header>
      <div className="picker">
        <label>
          {useCase.item_name}
          <select value={item} disabled={running} onChange={(e) => setItem(e.target.value)}>
            {useCase.items.map((i) => <option key={i.id} value={i.id}>{i.id}: {i.label}</option>)}
          </select>
        </label>
        <button className="primary" disabled={running} onClick={start}>{running ? 'Working…' : 'Run agents'}</button>
      </div>
      {error && <p role="alert" className="error">{error}</p>}
      {run && <Result run={run} onDecided={setRun} />}
      {(events.length > 0 || running) && <Steps events={events} running={running} />}
      {!running && <Ask useCase={useCase} />}
    </>
  )
}

function Ask({ useCase }) {
  const [question, setQuestion] = useState('')
  const [reply, setReply] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setReply(null)
    try {
      setReply(await post('/ask', { use_case: useCase.key, question }))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h3>Ask the documents</h3>
      <form className="picker" onSubmit={submit}>
        <label>
          Question
          <input value={question} required minLength={3} maxLength={300} onChange={(e) => setQuestion(e.target.value)} />
        </label>
        <button disabled={busy}>{busy ? 'Searching…' : 'Ask'}</button>
      </form>
      {error && <p role="alert" className="error">{error}</p>}
      {reply && <><p>{reply.answer}</p><Sections sections={reply.sections} /></>}
    </section>
  )
}

function History({ cases }) {
  const [runs, setRuns] = useState(null)
  const [open, setOpen] = useState(null)
  const [error, setError] = useState('')
  const load = () => get('/runs').then(setRuns).catch((e) => setError(e.message))
  useEffect(() => { load() }, [])
  const show = (id) => get(`/runs/${id}`).then(setOpen).catch((e) => setError(e.message))

  if (open) {
    const finished = open.events.at(-1)?.agent === 'result'
    return (
      <>
        <button onClick={() => { setOpen(null); load() }}>Back to the list</button>
        <header><h2>Run {open.id}: {open.item_id}</h2></header>
        {finished ? <Result run={open} onDecided={setOpen} /> : <p>This run did not finish.</p>}
        <Steps events={open.events} />
      </>
    )
  }
  return (
    <>
      <header><h2>History</h2></header>
      {error && <p role="alert" className="error">{error}</p>}
      {runs?.length === 0 && <p>There are no runs yet.</p>}
      {runs?.length > 0 && (
        <div className="card scroll">
          <table>
            <thead><tr><th>Run</th><th>Use case</th><th>Case</th><th>Recommendation</th><th>Your decision</th><th>Started</th><th /></tr></thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>{cases.find((c) => c.key === r.use_case)?.title ?? r.use_case}</td>
                  <td>{r.item_id}</td>
                  <td>{r.recommendation ? words(r.recommendation) : '–'}</td>
                  <td>{r.human_decision ? words(r.human_decision) : words(r.status)}</td>
                  <td>{new Date(r.started_at).toLocaleString()}</td>
                  <td><button aria-label={`Open run ${r.id}`} onClick={() => show(r.id)}>Open</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
