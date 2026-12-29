async function check(response) {
  if (response.ok) return response
  const body = await response.json().catch(() => ({}))
  throw new Error(typeof body.detail === 'string' ? body.detail : `Error ${response.status}`)
}

const json = (method, body) => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const get = async (path) => (await check(await fetch(`/api${path}`))).json()
export const post = async (path, body) =>
  (await check(await fetch(`/api${path}`, json('POST', body)))).json()

// Calls onEvent for every line that the server sends while the agents work.
export async function runAgents(useCase, itemId, onEvent) {
  const response = await check(
    await fetch('/api/runs', json('POST', { use_case: useCase, item_id: itemId })),
  )
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let rest = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    const lines = (rest + value).split('\n')
    rest = lines.pop()
    lines.filter(Boolean).forEach((line) => onEvent(JSON.parse(line)))
  }
}
