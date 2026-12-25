import { expect, test } from 'vitest'
import { imageSources } from '../src/imageSources'
test('failed Wikimedia thumbnails can retry their original file', () => {
  expect(imageSources('https://upload.wikimedia.org/wikipedia/commons/thumb/5/55/Picture.JPG/220px-Picture.JPG')).toEqual([
    'https://upload.wikimedia.org/wikipedia/commons/thumb/5/55/Picture.JPG/220px-Picture.JPG',
    'https://upload.wikimedia.org/wikipedia/commons/5/55/Picture.JPG',
  ])
})
test('other URLs stay unchanged, including lookalike hosts and embedded images', () => {
  for (const url of ['https://example.com/a.png', 'data:image/png;base64,eA==', 'https://upload.wikimedia.org.evil.test/wikipedia/commons/thumb/a/b/x/220px-x']) {
    expect(imageSources(url)).toEqual([url])
  }
})
