import { expect, test } from 'vitest'
import { createSSRApp, h } from 'vue'
import { renderToString } from 'vue/server-renderer'
import { parseDocument } from '../src/markdown'
import MarkdownBody from '../src/MarkdownBody'
import repeated from './fixtures/repeated.md?raw'
import code from './fixtures/code.md?raw'
import plain from './fixtures/plain.txt?raw'

test('distinguishes duplicates and identifies the supplied summary', () => {
  const doc = parseDocument(repeated)
  expect(doc.summary).toBe(0)
  expect(doc.duplicateIds).toBe(true)
  expect(doc.sections.map(s => [s.label, s.start, s.end])).toEqual([
    ['Summary', 2, 5], ['Risks', 5, 8], ['Risks', 8, 11],
  ])
})
test('ignores nested headings and preserves the intro, fences and table', async () => {
  const doc = parseDocument(code)
  expect(doc.sections.map(s => s.label)).toEqual(['Introduction', 'Setup'])
  const html = await renderToString(createSSRApp(() => h(MarkdownBody, doc.sections[1])))
  expect(html).toContain('<table>')
  expect(html).toContain('## not a heading')
})
test('plain text and title-only files are commentable', () => {
  expect(parseDocument(plain).opening).toContain('A memo')
  expect(parseDocument(plain).summary).toBe(-1)
  expect(parseDocument('# Only a title').sections[0].start).toBe(0)
  expect(parseDocument('# T\r\n### A\r\n#### B').sections.map(s => s.label)).toEqual(['A'])
})
test('rejects empty, binary and oversized documents', () => {
  for (const input of ['  ', 'a\0b', 'é'.repeat(524289)]) expect(() => parseDocument(input)).toThrow()
})
test('untrusted HTML and links stay inert while HTTPS images render', async () => {
  const doc = parseDocument('<script>alert(1)</script> ![alt](https://example.com/x) [site](https://example.com)')
  const html = await renderToString(createSSRApp(() => h(MarkdownBody, doc.sections[0])))
  expect(html).not.toMatch(/<(script|a)\b/)
  expect(html).toContain('<img')
  expect(html).toContain('referrerpolicy="no-referrer"')
  expect(html).toContain('&lt;script&gt;')
  expect(html).toContain('https://example.com')
})

test('embedded SVG renders as an image while active URLs remain inert', async () => {
  const svg = 'data:image/svg+xml;base64,PHN2Zy8+'
  const doc = parseDocument(`![Battery](${svg}) ![bad](javascript:alert%281%29)`)
  const html = await renderToString(createSSRApp(() => h(MarkdownBody, doc.sections[0])))
  expect(html).toContain(`src="${svg}"`)
  expect(html).not.toContain('src="javascript:')
})
