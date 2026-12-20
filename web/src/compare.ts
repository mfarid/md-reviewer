import type { Match, Comparison } from './api'

export function sectionText(source: string, section: { start: number; end: number }) {
  const lines = source.replace(/\r\n?/g, '\n').split('\n')
  return lines.slice(section.start, section.end).join('\n') + (section.end < lines.length ? '\n' : '')
}

export const hasChange = (m?: Match) => !!m && (m.previous === null || m.changed || m.moved)

export function changeName(m?: Match) {
  if (!m) return ''
  if (m.previous === null) return 'Added'
  if (m.changed && m.moved) return 'Changed & moved'
  if (m.changed) return 'Changed'
  if (m.moved) return 'Moved'
  return 'Unchanged'
}

export function summary(report: Comparison) {
  const rows = report.sections
  return [
    rows.filter(m => m.changed).length + ' changed',
    rows.filter(m => m.previous === null).length + ' added',
    rows.filter(m => m.moved).length + ' moved',
    report.removed.length + ' removed',
  ].join(' · ')
}

export function incomplete(original: string, proposed: string, report: Comparison) {
  return /^(?:diff --git |@@ |--- [^\n]+\n\+\+\+ |\*\*\* Begin Patch)/m.test(proposed.trim()) ||
    proposed.length < original.length / 2 ||
    report.removed.length >= Math.max(1, report.sections.length / 2)
}
