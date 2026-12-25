import MarkdownIt from 'markdown-it'
import type Token from 'markdown-it/lib/token.mjs'

const options = { html: false, maxNesting: 20 }
const md = new MarkdownIt('commonmark', options).enable(['table', 'strikethrough'])
const validateLink = md.validateLink.bind(md)
md.validateLink = url => /^data:image\/svg\+xml;base64,/i.test(url) || validateLink(url)
const prefix = /^\[([A-Za-z0-9_-]+)\]\s+/

export function parseDocument(source: string) {
  if (!source.trim() || source.includes('\0')) throw Error('Choose a nonempty text document.')
  if (new Blob([source]).size > 1024 * 1024) throw Error('Choose a document up to 1 MiB.')
  const lines = source.replace(/\r\n?/g, '\n').split('\n')
  const tokens = md.parse(source, {})
  const headings = tokens.flatMap((t, i) => {
    if (t.level || t.type !== 'heading_open' || !t.map) return []
    const raw = tokens[i + 1].content.trim()
    return [{
      level: Number(t.tag[1]), start: t.map[0], after: t.map[1],
      label: raw.replace(prefix, '') || 'Untitled section',
      id: raw.match(prefix)?.[1], token: i,
    }]
  })
  const hasText = (a: number, b: number) => lines.slice(a, b).some(line => line.trim())
  const title = headings[0]?.level === 1 && !hasText(0, headings[0].start) ? headings.shift() : undefined
  const start = title && hasText(title.after, lines.length) ? title.after : 0
  const depth = headings.some(h => h.level === 2) ? 2 : headings.reduce((n, h) => Math.min(n, h.level), 7)
  const units = headings.filter(h => h.level === depth)
  if (!units.length || hasText(start, units[0].start)) {
    units.unshift({
      start, after: start, label: units.length ? 'Introduction' : 'Document',
      id: undefined, level: 0, token: start && title ? title.token + 3 : 0,
    })
  }
  if (units.length > 5000) throw Error('Choose a document with up to 5,000 sections.')
  const ids = units.flatMap(h => h.id ? [h.id] : [])
  const sections = units.map((unit, i) => ({
    start: unit.start, end: units[i + 1]?.start ?? lines.length,
    label: unit.label, id: unit.id,
    // Render the unit heading separately. Keep nested headings and original link references.
    tokens: tokens.slice(unit.token + (unit.level ? 3 : 0), units[i + 1]?.token),
  }))
  const summary = sections.findIndex(s => /^(?:executive )?summary\s*:?$/i.test(s.label))
  return {
    sections, summary, duplicateIds: ids.length !== new Set(ids).size,
    opening: lines.slice(sections[0].start).join('\n').trim().slice(0, 280),
  }
}

export type MarkdownToken = Token
