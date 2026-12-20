import { diffLines, diffWordsWithSpace } from 'diff'

export interface Part { value: string; kind: 'same' | 'added' | 'deleted' }
export type DiffMode = 'Lines' | 'Words'
export interface Input { before: string; after: string; mode: DiffMode }

export function difference({before, after, mode}: Input): Part[] | null {
  const normalize = (s: string) => s.replace(/\r\n?/g, '\n')
  const options = { timeout: 1200, maxEditLength: 4000 }
  const changes = mode === 'Words'
    ? diffWordsWithSpace(normalize(before), normalize(after), options)
    : diffLines(normalize(before), normalize(after), options)
  if (!changes || changes.length > 4000) return null
  return changes.map(c => ({
    kind: c.added ? 'added' : c.removed ? 'deleted' : 'same', value: c.value,
  }))
}
