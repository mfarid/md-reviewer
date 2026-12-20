import { expect, test } from 'vitest'
import { feedback } from '../src/feedback'
import type { DocumentData } from '../src/api'

const request = { kind: 'request', origin_version: 1, resolved: false }
const doc = {
  title: 'Review', number: 1, source: 'Original text',
  sections: [
    { label: 'Summary', comments: [
      { ...request, line: 5, body: 'Last', quote: '30 days' },
      { ...request, line: 2, body: 'First' },
      { ...request, kind: 'note', body: 'Personal' },
      { ...request, resolved: true, body: 'Completed' },
    ] },
    { label: 'Risks', comments: [{ ...request, body: 'Check this' }] },
  ],
  unplaced: [{ ...request, body: 'Unplaced issue' }],
} as unknown as DocumentData

test('feedback is deterministic, ordered, exact and private by default', () => {
  const render = () => feedback(doc, ['S01'], false)
  expect(render()).toBe(render())
  expect(render()).toMatch(/\[S01\] Summary.*First.*30 days.*Last.*Risks.*Check this.*Unplaced issue/s)
  expect(render()).not.toMatch(/Personal|Completed|Original text/)
  expect(feedback(doc, [], true)).toContain(doc.source)
  expect(feedback({ ...doc, sections: [], unplaced: [] }, [], false)).toBe('')
})
