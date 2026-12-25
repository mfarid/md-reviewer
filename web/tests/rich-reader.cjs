// Run against an isolated server with an empty, disposable local-reviewer database.
// REVIEW_URL defaults to the feature-test server; never point this at real review data.
const { chromium } = require('playwright');
const base = process.env.REVIEW_URL || 'http://127.0.0.1:5299';
(async () => {
 const browser = await chromium.launch({headless:true, channel:'chrome'});
 const page = await browser.newPage({viewport:{width:1500,height:1000}});
 const errors=[]; page.on('pageerror', e=>errors.push(e.message)); page.on('console', m=>{if(m.type()==='error') errors.push(m.text())});
 await page.goto(base);
 await page.getByRole('button',{name:'New workspace',exact:true}).waitFor();
 page.once('dialog',d=>d.accept('Browser project'));
 await page.getByRole('button',{name:'New workspace',exact:true}).click();
 await page.getByLabel('Workspace',{exact:true}).selectOption({label:'Browser project'});
 const source='# Rich rendering\n\n## Visuals\n\n![tiny](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j6iQAAAAASUVORK5CYII=)\n\n```mermaid\nflowchart LR\n A[Import] --> B[Review]\n```\n\n| Short | Description |\n|---|---|\n| Yes | '+ 'long-value'.repeat(30)+' |\n';
 await page.locator('.drop-zone').evaluate((zone,text)=>{
   const dataTransfer=new DataTransfer();
   dataTransfer.items.add(new File([text],'rich.md',{type:'text/markdown'}));
   zone.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer}));
 },source);
 await page.locator('.mermaid-chart img').waitFor({timeout:30000});
 await page.waitForFunction(()=>[...document.querySelectorAll('.prose img')].every(i=>i.complete && i.naturalWidth>0));
 await page.getByRole('button',{name:'Focus',exact:true}).click();
 const width=await page.locator('.layout').evaluate(el=>el.getBoundingClientRect().width);
 if(width<1490) throw Error('Focus width '+width);
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
 if(overflow) throw Error('Table overflowed viewport');
 await page.screenshot({path:'/tmp/mdreviewer-features.png',fullPage:true});
 await page.goto(base);
 await page.getByRole('button',{name:'Remove',exact:true}).first().waitFor();
 page.once('dialog',d=>d.accept()); await page.getByRole('button',{name:'Remove',exact:true}).first().click();
 await page.getByText('No documents yet',{exact:true}).waitFor();
 if(errors.length) throw Error(errors.join('\n'));
 console.log('PASS: workspace creation, image and Mermaid rendering, full-width focus, table containment, library deletion');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
