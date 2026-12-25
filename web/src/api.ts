import { parseDocument } from './markdown'

export interface Coverage { total: number; reviewed: number; commented: number; covered: number }
interface Base { id: string; title: string }
export interface Recent extends Base { coverage: Coverage; section_count: number; comment_count: number; updated_at: string }
export type Kind = 'request' | 'note'
export type State = 'pending' | 'reviewed' | 'changes'
export interface Match {
  previous: number | null; changed: boolean; moved: boolean; inherited: boolean
}
export interface Comparison {
  sections: Match[]; removed: number[]; title_changed: boolean
  duplicate_ids: string[]; ambiguous_paths: boolean; unplaced: number; reattached: number
}
export interface ReviewItem {
  id: string; previous_number: number; old_index: number | null; label: string | null; acknowledged: boolean
}
export interface Comment {
  placed_line: number | null; removed_from: number | null
  id: string; body: string; created_at: string; kind: Kind; resolved: boolean
  quote: string; line: number | null; origin_version: number; origin_label: string
}
export interface Section {
  id: string; label: string; start: number; end: number; state: State; comments: Comment[]
}
export interface Entry { text: string; key: string; line: number | null; kind: Kind }
export interface Draft { editor?: string; comments: Record<number, Entry> }
export interface DocumentData extends Base {
  workspace: string | null
  coverage: Coverage; comparison: Comparison | null; items: ReviewItem[]
  images: Record<string, string>
  source: string; sections: Section[]; etag: string; version: string; active_version: string
  versions: (Base & { number: number; complete: boolean; created_at: string })[]
  number: number; draft: Partial<Draft>; token: number; complete: boolean; comment_count: number
  unplaced: Comment[]; position: { index?: number; filter?: string }
}
export class Stale extends Error {}
export const csrf = () => document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)?.[1] ?? ''

async function request(path: string, data?: unknown, etag?: string, method = data ? 'POST' : 'GET') {
  const res = await fetch('/api/v1/' + path, {
    method,
    headers: {
      'Content-Type': 'application/json', 'X-CSRFToken': csrf(),
      ...(etag && { 'If-Match': etag }),
    },
    body: data instanceof File ? data : JSON.stringify(data),
  })
  if (res.status === 412) throw new Stale('Another tab saved changes. Download any unsaved work before reloading.')
  if (res.status === 403) throw Error('Sign in again in another tab, then retry.')
  if (!res.ok) {
    const details = await res.json().catch(() => null)
    const message = details && Object.values(details)[0]
    throw Error(typeof message === 'string' ? message : Array.isArray(message) && typeof message[0] === 'string'
      ? message[0] : res.status === 400 ? 'Check the file format, size and contents.' : 'Unable to save. Check Docker and retry.')
  }
  return res
}

async function snapshot(path: string, data?: unknown, etag?: string, method?: string): Promise<DocumentData> {
  const res = await request(path, data, etag, method)
  return { ...await res.json(), etag: res.headers.get('ETag') }
}

const root = (d: DocumentData) => 'documents/' + d.id + '/'
const ranges = (s: string) => parseDocument(s).sections.map(({ start, end }) => ({ start, end }))
export const repository = {
  async attachImages(d: DocumentData, images: Map<string, string>): Promise<Record<string, string>> {
    return (await request(root(d) + 'versions/' + d.version + '/images/', { images: Object.fromEntries(images) })).json()
  },
  async workspaces(): Promise<{id: string; name: string}[]> { return (await request('workspaces/')).json() },
  async addWorkspace(name: string): Promise<{id: string; name: string}> { return (await request('workspaces/', { name })).json() },
  async page(workspace: string, page: number, q: string, text: boolean): Promise<{results: Recent[]; count: number}> {
    return (await request('documents/?' + new URLSearchParams({ workspace, page: String(page), q, text: String(text) }))).json()
  },
  move: (d: DocumentData, workspace: string) => snapshot(root(d), { workspace }, d.etag, 'PATCH'),
  async list(): Promise<Recent[]> { return (await request('documents/')).json() },
  async search(query: string): Promise<string[]> {
    return (await request('documents/search/', { query })).json()
  },
  get: (id: string) => snapshot('documents/' + id + '/'),
  create: (source: string, filename: string, request_id: string, workspace?: string, images?: Record<string, string>) =>
    snapshot('documents/', { images, request_id, source, filename, workspace, sections: ranges(source) }),
  comment: (d: DocumentData, id: string, e: Entry) =>
    snapshot('sections/' + id + '/comments/', { body: e.text, kind: e.kind, line: e.line, request_id: e.key }, d.etag),
  edit: (d: DocumentData, id: string, patch: {body?: string; resolved?: boolean; kind?: Kind; section_id?: string}) =>
    snapshot('comments/' + id + '/', patch, d.etag, 'PATCH'),
  decide: (d: DocumentData, id: string, state: State) =>
    snapshot('sections/' + id + '/decision/', { state }, d.etag, 'PATCH'),
  complete: (d: DocumentData) => snapshot(root(d) + 'complete/', {}, d.etag, 'PATCH'),
  async draft(d: DocumentData, token: number, draft: Draft): Promise<number> {
    const result = await request(root(d) + 'draft/', { base: d.version, token, draft }, undefined, 'PUT')
    return (await result.json()).token
  },
  position: (d: DocumentData, index: number, filter: string) =>
    request(root(d) + 'position/', { base: d.version, index, filter }, undefined, 'PUT'),
  async preview(d: DocumentData, source: string): Promise<{title: string; comparison: Comparison}> {
    const result = await request(root(d) + 'versions/preview/', {
      source, sections: ranges(source), request_id: crypto.randomUUID(), base: d.version,
    }, d.etag)
    return result.json()
  },
  acknowledge: (d: DocumentData, item: ReviewItem) =>
    snapshot('review-items/' + item.id + '/', { acknowledged: !item.acknowledged }, d.etag, 'PATCH'),
  revision: (d: DocumentData, source: string, token: number, request_id: string) =>
    snapshot(root(d) + 'versions/', { source, request_id, sections: ranges(source), token, base: d.version }, d.etag),
  version: (d: DocumentData, id: string) => snapshot(root(d) + 'versions/' + id + '/'),
  backup: async (d: DocumentData) => (await request(root(d) + 'export/')).blob(),
  remove: (d: DocumentData) => request(root(d), undefined, d.etag, 'DELETE'),
  restore: (file: File) => snapshot('imports/', file),
}
