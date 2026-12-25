// Run with REVIEW_URL pointing at a disposable local-reviewer server.
const { chromium, webkit } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const os = require('node:os')

async function test(engine, folder) {
  const browser = await engine.launch()
  try {
    const page = await browser.newPage()
    page.setDefaultTimeout(6000)
    const home = async () => {
      await page.goto(process.env.REVIEW_URL)
      await page.waitForSelector('.import:not([aria-busy=true]) .primary:enabled')
    }
    await home()
    assert.equal(await page.locator('.import textarea').count(), 0)
    const choose = page.locator('.import input[accept]')
    await choose.setInputFiles({ name: 'bad.md', mimeType: 'text/markdown', buffer: Buffer.from([255]) })
    await page.getByText(/Choose a UTF-8/).waitFor()
    await choose.setInputFiles(path.join(folder, 'example.md'))
    await page.locator('.reading').waitFor()
    await home()
    const selectFolder = page.locator('[webkitdirectory]')
    await selectFolder.setInputFiles(folder)
    await page.waitForFunction(() => document.querySelector('.reading img')?.naturalWidth === 32)
    await home()
    const second = path.join(folder, 'second.md')
    await fs.writeFile(second, '# Second\n\nSecond document body')
    await selectFolder.setInputFiles(folder)
    await page.locator('.folder-choice select').selectOption({label:path.basename(folder) + '/second.md'})
    await page.getByText('Second document body', {exact:true}).last().waitFor()
    await fs.unlink(second)
    console.log(engine.name(), 'PASS: invalid file recovery, instant opening, single and multiple Markdown folders, local SVG')
  } finally { await browser.close() }
}

async function main() {
  const folder = await fs.mkdtemp(path.join(os.tmpdir(), 'review files '))
  try {
    await fs.writeFile(path.join(folder, 'example.md'), '# Document\n\n![Art](art.svg)')
    await fs.writeFile(path.join(folder, 'art.svg'), '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="16"><circle r="8"/></svg>')
    for (const engine of [chromium, webkit]) await test(engine, folder)
  } finally { await fs.rm(folder, {recursive:true, force:true}) }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
