import { expect, test } from 'vitest'
import { embedImages } from '../src/images'

// Exercise browser file reads without a DOM.
class Reader {
  result = ''
  onload?: () => void
  async readAsDataURL(blob: Blob) {
    this.result = `data:${blob.type};base64,${Buffer.from(await blob.arrayBuffer()).toString('base64')}`
    this.onload?.()
  }
}
Object.assign(globalThis, { FileReader: Reader })
function image(path: string, body: string, type = 'image/png') {
  const file = new File([body], path.split('/').pop()!, { type })
  Object.defineProperty(file, 'webkitRelativePath', { value: path })
  return file
}
test('folder images resolve by full path, including SVG and duplicate basenames', async () => {
  const result = await embedImages('![x](../assets/x.png)\n![s](battery.svg)\n![r](https://example.com/x.png)', [
    image('repo/assets/x.png', 'right'), image('repo/other/x.png', 'wrong'),
    image('repo/docs/battery.svg', '<svg/>', 'image/svg+xml'),
  ], 'repo/docs/README.md')
  expect(result.count).toBe(2)
  expect(result.source).toContain(Buffer.from('right').toString('base64'))
  expect(result.source).toContain('data:image/svg+xml;base64,')
  expect(result.source).toContain('https://example.com/x.png')
})
test('companion import preserves code examples, handles references and skips ambiguous names', async () => {
  const result = await embedImages('```md\n![example](x.png)\n```\n`x.png`\n![x](x.png)\n![ref][pic]\n\n[pic]: x.png', [image('repo/x.png', 'x')])
  expect(result.source).toContain('`x.png`')
  expect(result.source).toContain('![example](x.png)')
  expect(result.source).toContain('[pic]: data:image/png;base64,')
  const ambiguous = await embedImages('![x](x.png)', [image('a/x.png', 'a'), image('b/x.png', 'b')])
  expect(ambiguous.count).toBe(0)
})
