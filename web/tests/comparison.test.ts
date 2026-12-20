import { expect, test } from 'vitest'
import { difference } from '../src/diff'
import { sectionText, changeName, hasChange, incomplete } from '../src/compare'
import { parseDocument } from '../src/markdown'
import type { Comparison } from '../src/api'
import before from './fixtures/verify-v1.md?raw'
import after from './fixtures/verify-v2.md?raw'

test('full source and individual diffs retain whitespace, digits and metadata', () => {
  const retention = sectionText(before, parseDocument(before).sections[1])
  expect(retention).toBe('## [S02] Retention\nKeep records for 30 days.\n\n')
  const lines = difference({before, after, mode: 'Lines'})!
  expect(lines.filter(p => p.kind !== 'added').map(p => p.value).join('')).toBe(before)
  expect(lines.filter(p => p.kind !== 'deleted').map(p => p.value).join('')).toBe(after)
  const words = difference({before: retention, after: retention.replace('30', '90'), mode:'Words'})!
  expect(words).toContainEqual({kind:'added', value:'90'})
  expect(words).toContainEqual({kind:'deleted', value:'30'})
  expect(difference({before:'  x\n', after:' x\n', mode:'Lines'})?.[0].kind).toBe('deleted')
  expect(difference({before:'  x\r\n', after:'  x\n', mode:'Lines'})).toEqual([{kind:'same', value:'  x\n'}])
})

test('changed filter includes moves and additions and preview warns about patches', () => {
  const match = { previous: 0, moved: false, changed: false, inherited: true }
  expect(hasChange(match)).toBe(false)
  expect(hasChange({...match, previous: null})).toBe(true)
  expect(changeName({...match, moved:true, changed:true})).toBe('Changed & moved')
  const report: Comparison = {sections:[match], removed:[], title_changed:false, reattached:0, unplaced:0, duplicate_ids:[], ambiguous_paths:false}
  expect(incomplete('old', '@@ -1,3 +1,2 @@\n-new', report)).toBe(true)
  expect(incomplete(before, after, report)).toBe(false)
  expect(incomplete(before, after, {...report, removed:[0,1]})).toBe(true)
})
