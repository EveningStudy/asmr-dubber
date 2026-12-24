// Run against the portable interface with ASMR_TEST_PLAYWRIGHT pointing to Playwright.
const assert=require('node:assert/strict');
const {chromium}=require(process.env.ASMR_TEST_PLAYWRIGHT||'playwright');
(async()=>{
  const browser=await chromium.launch({headless:true,channel:'msedge'});
  const page=await browser.newPage();
  await page.goto(process.env.ASMR_TEST_URL||'http://127.0.0.1:7860/');
  // The search box gets its text once the page has loaded its settings.
  await page.locator('#home input[placeholder]').first().waitFor();
  await page.waitForTimeout(300);
  for(const [open,close] of [['#wizard.on','#wizardSkip'],['#dialog.on','#dialog [data-close]']]){
    if(await page.locator(open).isVisible()){
      await page.locator(close).first().click();
      await page.locator(open).waitFor({state:'hidden'});
    }
  }
  const fits=async(name,width)=>{
    const actual=await page.evaluate(()=>document.documentElement.scrollWidth);
    assert(actual<=width,`${name} at ${width}px overflows to ${actual}px`);
  };
  for(const width of [1440,900,390]){
    await page.setViewportSize({width,height:1000});
    await fits('home',width);
    await page.locator('#home [data-go="settings"]').click();
    for(const tab of ['general','models','keys','advanced','storage','logs','about']){
      await page.locator(`#setNav [data-set="${tab}"]`).click();
      await fits(`settings/${tab}`,width);
    }
    await page.locator('#leaveSettings').click();
    await page.locator('#home.on').waitFor();
  }
  await browser.close();
})().catch(error=>{console.error(error);process.exit(1)});
