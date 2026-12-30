from pathlib import Path
import os,tempfile,json,re
R=Path(__file__).resolve().parents[1];os.environ['TMPDIR']=str(R/'tmp');tempfile.tempdir=str(R/'tmp')
from playwright.sync_api import sync_playwright
D=json.loads((R/'reports/dashboard_data.json').read_text());out=R/'results/audit';errors=[];network=[];tests=[]
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True,downloads_path=str(R/'tmp'),args=['--disable-background-networking','--disable-component-update'])
 context=browser.new_context(viewport={'width':1440,'height':1100});context.set_offline(True);page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
 page.goto(next((R/'reports').glob('*.html')).as_uri(),wait_until='load');page.wait_for_function('window.experimentReady === true',timeout=30000);page.wait_for_timeout(800)
 def count():return int(re.sub(r'\D','',page.locator('#kRounds').inner_text()))
 assert count()==6345;tests.append('initial_count_6345');assert page.locator('.js-plotly-plot').count()==5;tests.append('five_charts_rendered')
 page.select_option('#topicFilter','screen');page.select_option('#conditionFilter','High');expected=sum(D['sessions'][q[0]]['topic']=='screen' and D['sessions'][q[0]]['condition']=='High' for q in D['queries']);assert count()==expected;tests.append('topic_condition_filter_matches_data')
 options=page.locator('#sessionSelect option').evaluate_all('(nodes)=>nodes.map(x=>x.value)');page.select_option('#sessionSelect',options[-1]);page.locator('#querySlider').evaluate('(e)=>{e.value=e.max;e.dispatchEvent(new Event("input"))}');assert page.locator('#candidates .candidate').count()>0;tests.append('session_and_query_navigation')
 page.click('#resetButton');assert count()==6345;multi=next(i for i,s in enumerate(D['sessions']) if s['id']=='f86105405d7d4c87bbfcd6b91d5d53a3');page.select_option('#sessionSelect',str(multi));assert page.locator('#candidates .candidate.selected').count()==2;tests.append('reopened_set_displays_both_selected_candidates');page.select_option('#metricSelect','macro_f1');assert 'macro_f1' in page.locator('#modelChart').inner_text();tests.append('metric_switch');page.select_option('#metricSelect','auroc');page.wait_for_timeout(500)
 page.screenshot(path=str(out/'dashboard_desktop.png'),full_page=True);page.locator('#behavior').screenshot(path=str(out/'dashboard_behavior.png'));page.locator('#sessions').screenshot(path=str(out/'dashboard_session.png'))
 assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+2');tests.append('desktop_no_horizontal_overflow')
 page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(500);overflow=page.evaluate('document.documentElement.scrollWidth-window.innerWidth');assert overflow<=2,overflow;tests.append('mobile_no_horizontal_overflow');page.screenshot(path=str(out/'dashboard_mobile.png'),full_page=True)
 assert not errors,errors;assert not network,network;tests.extend(['no_javascript_errors','offline_no_external_requests']);browser.close()
result=dict(tests=tests,javascript_errors=errors,external_requests=network,status='passed');(out/'browser_qa.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
