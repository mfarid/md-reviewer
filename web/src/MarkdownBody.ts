import { h, type VNodeChild } from 'vue'
import MermaidChart from './MermaidChart.vue'
import MarkdownImage from './MarkdownImage.vue'
import CommentMarker from './CommentMarker.vue'
import type { Comment } from './api'
import type { MarkdownToken } from './markdown'

const allowed = new Set([
  'p', 'blockquote', 'ul', 'ol', 'li', 'strong', 'em', 's',
  'table', 'thead', 'tbody', 'tr', 'th', 'td', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
])

// Never pass through HTML, arbitrary token attributes, or navigable user URLs.
type Props = { tokens: MarkdownToken[]; markers?: Map<number | null, Comment[]>; annotate?: (line: number) => void }

function render(tokens: MarkdownToken[], annotate?: Props['annotate'], markers?: Props['markers']) {
  const root: VNodeChild[] = []
  const stack = [root]
  for (const t of tokens) {
    const current = stack[stack.length - 1]
    if (t.nesting === -1) {
      stack.pop()
    } else if (t.nesting === 1) {
      const children: VNodeChild[] = []
      const tag = allowed.has(t.tag) && !t.hidden ? t.tag : 'span'
      const props = tag === 'ol' ? { start: t.attrGet('start') } : {}
      if (annotate && t.type === 'paragraph_open' && t.map) {
        const line = t.map[0]
        children.push(h(CommentMarker, {
          class: 'anchor', line, entries: markers?.get(line), onClick: () => annotate(line),
        }))
      }
      if (t.type === 'link_open') {
        const url = t.attrGet('href')
        current.push(h('span', { class: 'link-text' }, children), url ? ' (' + url + ')' : '')
        if (url && /^https?:\/\//i.test(url)) {
          current.push(h('button', { class: 'copy-url', onClick: async (event: Event) => {
            const button = event.currentTarget as HTMLButtonElement
            try {
              await navigator.clipboard.writeText(url)
              button.textContent = 'Copied'
            } catch { button.textContent = 'Select URL to copy' }
          } }, 'Copy URL'))
        }
      } else {
        current.push(h(tag, props, children))
      }
      stack.push(children)
    } else if (t.type === 'inline') current.push(render(t.children ?? []))
    else if (t.type === 'image') current.push(h(MarkdownImage, { src: t.attrGet('src') || '', alt: t.content, title: t.attrGet('title') || undefined }))
    else if (t.type === 'fence' && t.info.trim().split(/\s/)[0].toLowerCase() === 'mermaid') current.push(h(MermaidChart, { source: t.content }))
    else if (t.type === 'fence' || t.type === 'code_block') current.push(h('pre', h('code', t.content)))
    else if (t.type === 'code_inline') current.push(h('code', t.content))
    else if (t.type === 'softbreak') current.push('\n')
    else if (t.type === 'hardbreak' || t.type === 'hr') current.push(h(t.tag))
    else current.push(t.content)
  }
  return root
}

export default function MarkdownBody({ tokens, annotate, markers }: Props) {
  return h('div', { class: 'prose' }, render(tokens, annotate, markers))
}
