import MarkdownIt from 'markdown-it'
const parser = new MarkdownIt('commonmark')
function normalize(path: string) {
  const parts: string[] = []
  for (const part of path.split('/')) {
    if (part === '..') parts.pop()
    else if (part && part !== '.') parts.push(part)
  }
  return parts.join('/')
}
type ImageBridge = { postMessage(paths: string[]): Promise<Record<string, string>> }
export const imageBridge = (globalThis as { webkit?: { messageHandlers?: { localImages?: ImageBridge } } })
  .webkit?.messageHandlers?.localImages

export async function nearbyImages(source: string) {
  const paths = new Map<string, string>()
  for (const token of parser.parse(source, {})) {
    for (const child of token.children ?? []) {
      const src = child.type === 'image' && child.attrGet('src')
      if (!src || /^(?:[a-z]+:|\/)/i.test(src)) continue
      try { paths.set(src, decodeURIComponent(src.split(/[?#]/)[0])) } catch { continue }
    }
  }
  const files = await imageBridge?.postMessage([...new Set(paths.values())])
  const images = new Map<string, string>()
  for (const [src, path] of paths) {
    if (files && Object.hasOwn(files, path)) images.set(src, files[path])
  }
  return images
}

export async function embedImages(source: string, files: File[], markdownPath = '') {
  const directory = markdownPath.slice(0, markdownPath.lastIndexOf('/') + 1)
  const replacements = new Map<string, string>()
  for (const token of parser.parse(source, {})) {
    for (const child of token.children || []) {
      if (child.type !== 'image') continue
      const src = child.attrGet('src') || ''
      if (/^(?:[a-z]+:|\/\/)/i.test(src) || replacements.has(src)) continue
      let path: string
      try { path = decodeURIComponent(src.split(/[?#]/)[0]) } catch { continue }
      const matches = files.filter(file => markdownPath
        ? normalize(file.webkitRelativePath) === normalize(directory + path)
        : file.name === path.split('/').pop())
      if (matches.length !== 1) continue
      const file = matches[0]
      const mime = file.type || (/\.svg$/i.test(file.name) ? 'image/svg+xml' : '')
      if (!/^image\/(png|jpeg|gif|webp|avif|svg\+xml)$/.test(mime)) continue
      if (file.size > 700000) throw Error('Companion images must fit within the 1 MiB document limit.')
      const data = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(String(reader.result))
        reader.onerror = () => reject(Error(`Could not read ${file.name}.`))
        reader.readAsDataURL(new Blob([file], { type: mime }))
      })
      replacements.set(src, data)
    }
  }
  return replaceImages(source, replacements)
}

export function replaceImages(source: string, replacements: Map<string, string>) {
  if (!replacements.size) return { source, count: 0 }
  // Replace image destinations only, preserving code examples and ordinary links.
  const protectedLines = new Set<number>()
  for (const token of parser.parse(source, {})) {
    if ((token.type === 'fence' || token.type === 'code_block') && token.map) {
      for (let line = token.map[0]; line < token.map[1]; line++) protectedLines.add(line)
    }
  }
  let result = source
  for (const [src, data] of replacements) {
    const escaped = src.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    result = result.split('\n').map((line, index) => protectedLines.has(index) ? line : line.replace(new RegExp(`(!\\[[^\\]\\n]*\\]\\(<?)${escaped}(?=>?(?:\\s+["']|\\)))`, 'g'), (_, prefix) => prefix + data)).join('\n')
    result = result.replace(new RegExp(`(^ {0,3}\\[[^\\]\\n]+\\]:\\s*<?)${escaped}(?=>?(?:\\s|$))`, 'gm'), (_, prefix) => prefix + data)
  }
  if (new Blob([result]).size > 1024 * 1024) throw Error('Markdown with embedded images exceeds 1 MiB. Use smaller images or web image URLs.')
  return { source: result, count: replacements.size }
}
