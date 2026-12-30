from pathlib import Path
import os,tempfile,json
R=Path(__file__).resolve().parents[1];E=R/'extensions';os.environ['TMPDIR']=str(R/'tmp');tempfile.tempdir=str(R/'tmp')
from playwright.sync_api import sync_playwright
errors=[];network=[];tests=[]
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True,downloads_path=str(R/'tmp'),args=['--disable-background-networking','--disable-component-update'])
 context=browser.new_context(viewport={'width':1440,'height':1100});context.set_offline(True);page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
 page.goto(next((R/'reports').glob('*.html')).as_uri(),wait_until='load');page.wait_for_function('window.experimentReady && window.extensionsReady');page.wait_for_timeout(500)
 assert page.locator('#extensions').count()==1;assert page.locator('a[href="#extensions"]').count()==1;tests.append('one_extension_section_and_navigation_link')
 assert page.locator('.extension-figure').count()==8;assert page.locator('.extension-figure').evaluate_all('(nodes)=>nodes.every(x=>x.complete && x.naturalWidth>0)');tests.append('all_8_embedded_extension_figures_loaded')
 for value,count in [('30',4486),('120',3935),('60',4317)]:
  page.select_option('#extensionWindow',value);n=int(page.locator('#extensionWindowTable tbody tr').first.locator('td').nth(1).inner_text());assert n==count
 tests.append('30_60_120_second_cohort_controls_match_results')
 assert page.locator('.js-plotly-plot').count()==5;tests.append('baseline_interactive_charts_preserved')
 assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2');tests.append('desktop_no_horizontal_overflow')
 page.locator('#extensions').screenshot(path=str(E/'results/audit/extension_desktop.png'))
 page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(500);assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2');tests.append('mobile_no_horizontal_overflow');page.locator('#extensions').screenshot(path=str(E/'results/audit/extension_mobile.png'))
 assert not errors,errors;assert not network,network;tests.extend(['no_javascript_errors','offline_no_external_requests']);browser.close()
r=dict(status='passed',checks=tests,javascript_errors=errors,external_requests=network);(E/'results/audit/browser_qa.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
