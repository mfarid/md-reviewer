const assert = require('node:assert/strict')

// Time user actions through DOM update and a frame for rendering. Exclude
// Playwright actionability delays, input generation and time spent typing.
module.exports = async function measure(page) {
  const source = Array.from({ length: 100 }, (_, i) =>
    ('## Section ' + i + '\nKeep for 30 days. ' + 'A line of ordinary text. '.repeat(39)).padEnd(1023, '.') + '\n'
  ).join('')
  assert.equal(Buffer.byteLength(source), 102400)
  const samples = []
  const click = name => page.getByRole('button', { name }).first().click()
  const measure = (control, selector, text) => control.evaluate((button, [selector, text]) => {
    const start = performance.now()
    if (text) {
      const transfer = new DataTransfer()
      transfer.items.add(new File([text], 'timing.md', {type:'text/markdown'}))
      button.dispatchEvent(new DragEvent('drop', {dataTransfer:transfer}))
    } else button.click()
    return new Promise((resolve, reject) => {
      function check() {
        if (document.querySelector(selector)) requestAnimationFrame(() => resolve(performance.now() - start))
        else if (performance.now() - start > 10000) reject(Error(selector))
        else requestAnimationFrame(check)
      }
      check()
    })
  }, [selector, text])
  const button = name => page.getByRole('button', { name }).first()
  for (let run = 0; run <= 6; run++) {
    const worst = run === 6
    const original = worst ? 'repeat\n'.repeat(6000) : source
    const revision = worst ? 'other\n'.repeat(6000) : source.replace('30 days', '90 days')
    const outline = await measure(page.locator('.drop-zone'), worst ? '#section-0' : 'nav button[aria-current]:nth-last-child(100)', original)
    const change = worst ? 0 : await measure(page.locator('nav button[aria-current]').last(), '#section-99')
    await click('Add revision')
    await page.locator('dialog input[type=file]').setInputFiles({
      name: 'revision.md', mimeType: 'text/markdown', buffer: Buffer.from(revision),
    })
    await page.locator('.compare textarea').last().waitFor()
    const diff = await measure(button('Preview revision'), worst ? '.diff-view .compare' : '.diff-text .added')
    if (worst) {
      assert.deepEqual(await page.locator('.diff-view textarea').evaluateAll(nodes => nodes.map(n => n.value)), [original, revision])
      console.log('Repetitive input fallback (ms)', Math.round(diff))
      break
    }
    if (run) samples.push([outline, change, diff].map(Math.round))
    await click('Close')
    await page.getByRole('link', {name:'Documents'}).click()
  }
  const medians = [0, 1, 2].map(i => samples.map(row => row[i]).sort((a,b) => a-b)[2])
  console.log('Warm samples [outline, switch, comparison] ms', JSON.stringify(samples), 'medians', medians)
  assert.ok(medians[0] < 1000 && medians[1] < 100 && medians[2] < 2000)
}
