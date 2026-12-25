export function imageSources(src: string): string[] {
  const sources = [src]
  try {
    const url = new URL(src)
    // Wikimedia can retire thumbnail sizes while keeping the original file.
    if (url.protocol === 'https:' && url.hostname === 'upload.wikimedia.org') {
      const match = url.pathname.match(/^(\/wikipedia\/[^/]+)\/thumb\/(.+)\/[^/]+$/)
      if (match) {
        url.pathname = `${match[1]}/${match[2]}`
        url.search = ''
        sources.push(url.href)
      }
    }
  } catch { /* Embedded or local image. */ }
  return sources
}
