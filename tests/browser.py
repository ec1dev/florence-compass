"""Device-size browser checks. Requires the matching Playwright browser download."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json, os, re, sys
from playwright.sync_api import sync_playwright,expect
from system import service

def run(url,engine):
    errors=[]
    measures=[]
    with sync_playwright() as runner:
        browser=getattr(runner,engine).launch(
            **({'executable_path':os.environ['CHROMIUM_BIN']} if engine=='chromium' and os.getenv('CHROMIUM_BIN') else {}))
        page=browser.new_page(viewport={'width':390,'height':844},has_touch=True, is_mobile=True)
        page.set_default_timeout(10000)
        page.on('pageerror',lambda err:errors.append(str(err)))
        page.goto(url)
        def layout(tag):
            dims=page.evaluate('''() => {
              const outside=[...document.querySelectorAll("button,summary,label,textarea,select,input")].filter(el=>{
                const box=el.getBoundingClientRect();
                return box.width && (box.right>innerWidth+1 || box.left< -1);
              }).map(el=>el.outerHTML.slice(0,60));
              const small=[...document.querySelectorAll("button,summary")].filter(el=>{
                const box=el.getBoundingClientRect();
                return box.width && (box.height<44 || box.width<44);
              }).map(el=>el.outerHTML.slice(0,60));
              return {width:innerWidth, content:document.documentElement.scrollWidth,outside,small};
            }''')
            measures.append(dict(screen=tag,**dims))
            assert dims['content']<=dims['width'] and not dims['outside'] and not dims['small'],(tag,dims)
            if os.getenv('CAPTURE'):
                folder=Path(os.environ['CAPTURE'])
                folder.mkdir(exist_ok=True,parents=True)
                page.screenshot(path=str(folder/f'{engine}-{tag}.png'),full_page=True)
        def click(label):
            page.get_by_role('button',name=label,exact=True).first.click()
        def title(label):
            expect(page.get_by_role('heading',name=label,exact=True).first).to_be_visible()
        def enter(text):
            page.locator('textarea').fill(text)
            click("Find care")
        title('Find a specialist for Sam')
        layout('start')
        page.locator('textarea').fill("neurlogist nearby pls")
        page.get_by_role('button', name='Allergist within 30 minutes').first.click()
        expect(page.get_by_role('button', name='Keep draft')).to_be_focused()
        click("Keep draft")
        expect(page.locator('textarea')).to_be_focused()
        expect(page.locator('textarea')).to_have_value("neurlogist nearby pls")
        page.reload()
        expect(page.locator('textarea')).to_have_value("neurlogist nearby pls")
        click("Find care")
        title("Which Juniper plan does Sam have?")
        expect(page.locator('h1')).to_be_focused()
        layout('plan')
        click("Juniper PPO")
        title("Coral Point Pediatrics")
        layout("result")
        # A shared class name once applied card padding to the insurance SVG.
        assert page.locator(".facts svg").first.evaluate(
            "el => getComputedStyle(el).padding === '0px' && el.getBoundingClientRect().width < 28"
        )
        page.locator('summary').filter(has_text='Why this office?').first.click()
        page.locator('summary').filter(has_text='Where this came from').first.click()
        expect(page.locator('article time').first).to_be_visible()
        layout('sources')
        page.locator('summary').filter(has_text='What to ask').first.click()
        expect(page.locator('.script')).to_contain_text('Juniper PPO')
        expect(page.locator('.script')).not_to_contain_text('Sam')
        click("Copy questions")
        expect(page.locator('.call [role=status]')).to_contain_text(
            re.compile('Copied to clipboard|Select the questions'))
        page.emulate_media(color_scheme="dark", reduced_motion="reduce")
        layout('night')
        page.emulate_media(color_scheme="light", reduced_motion="no-preference")
        # Allow the commit then discard the response.
        def lost(route):
            assert route.fetch().status==200
            route.abort()
        page.route('**/api/action',lost,times=1)
        page.get_by_role("button",name="Save this office Coral Point Pediatrics").click()
        page.get_by_role("button",name="Retry").wait_for()
        click("Retry")
        expect(page.locator("#saved")).to_contain_text("1")
        page.reload()
        expect(page.locator("#saved")).to_contain_text("1")
        page.locator("#saved").click()
        title("Saved offices")
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()
        click("See backup options")
        title("Offices to check")
        expect(page.locator("article")).to_have_count(3)
        page.set_viewport_size({'width':320,'height':800})
        layout('320-results')
        page.evaluate("document.documentElement.style.fontSize='200%'")
        assert page.evaluate("getComputedStyle(document.documentElement).fontSize")=="32px"
        layout("320-results-200")
        page.locator('.settings summary').click()
        click('Juniper HMO')
        expect(page.locator('.note').first).to_contain_text('HMO')
        page.locator('#saved').click()
        page.get_by_role('button',name='Coral Point Pediatrics').click()
        expect(page.locator('dialog .alert')).to_contain_text('doesn’t pass')
        layout('320-dialog-200')
        click('Close saved offices')
        click("← New search")
        title("Find a specialist for Sam")
        layout("320-home-200")
        page.set_viewport_size({'width':1100,'height':860})
        page.reload()
        title("Find a specialist for Sam")
        layout('desktop')
        enter('nearby neuro, I’m exhausted')
        title('Let’s adjust the search')
        click('Use only these details')
        expect(page.locator('#content')).to_contain_text('Left out with your approval')
        click("← New search")
        title("Find a specialist for Sam")
        enter('<b id="oops">hello</b> cardiology')
        title("Let’s adjust the search")
        assert page.locator('#oops').count()==0
        click("← New search")
        title("Find a specialist for Sam")
        assert page.locator('#oops').count()==0
        page.set_viewport_size({'width':390,'height':844})
        enter('allergist for my second child')
        title('Let’s adjust the search')
        expect(page.locator('article')).to_have_count(0)
        expect(page.locator('[data-action=use_known]')).to_have_count(0)
        expect(page.locator('#content')).to_contain_text('someone else')
        enter('find a doctor who takes Acorn Gold')
        expect(page.locator('#content')).to_contain_text('paused')
        expect(page.locator('article')).to_have_count(0)
        expect(page.locator('[data-action=specialty]')).to_have_count(0)
        expect(page.locator('[data-action=use_known]')).to_have_count(0)
        layout('unsupported')
        enter('neuro')
        title('Which Juniper plan does Sam have?')
        click('Juniper PPO')
        title('Elm Hill Pediatrics')
        click("← New search")
        title("Find a specialist for Sam")
        enter("cardiologist? we just switched to First Care")
        title("Let’s adjust the search")
        expect(page.locator('#content')).to_contain_text('paused')
        expect(page.locator('article')).to_have_count(0)
        page.reload()
        title("Let’s adjust the search")
        enter("neuro")
        title("Which Juniper plan does Sam have?")
        click("Juniper PPO")
        title("Elm Hill Pediatrics")
        request = "neuro within 25 minutes or a cardiologist in 2 weeks"
        for key, keep, omit in [('neuro','25 min drive','14 days'),('cardio','14 days','25 min drive')]:
            click("← New search")
            title("Find a specialist for Sam")
            enter(request)
            title('Which type of care should I look for first?')
            branch = page.locator(f'button.branch[data-value={key}]')
            expect(branch).to_contain_text(keep)
            expect(branch).not_to_contain_text(omit)
            if key == 'neuro':
                layout('specialties')
                page.reload()
                expect(branch).to_be_visible()
            branch.click()
            expect(page.locator('article.lead h1')).to_be_visible()
            expect(page.locator('.recap')).to_contain_text(keep)
            expect(page.locator('.recap')).not_to_contain_text(omit)
        trial = browser.new_page(viewport={'width':390,'height':852}, has_touch=True, is_mobile=True)
        trial.goto(url)
        trial.get_by_role("button", name="A heart doctor who can see Sam soon").click()
        expect(trial.locator('h1')).to_have_text("Willow Falls Pediatrics")
        trial.get_by_role("button", name="See backup options").click()
        for plan, office in [('ppo','Meadow Landing'),('hmo','Cedar Landing')]:
            expect(trial.locator(f'#preview-{plan}')).to_contain_text(office)
        trial.get_by_role("button", name="Juniper PPO", exact=True).click()
        expect(trial.locator('article').nth(1)).to_contain_text("Meadow Landing")
        trial.close()
        page.set_viewport_size({'width':1100,'height':860})
        page.goto(url+"/eval")
        page.get_by_text("Eligible first leads").wait_for()
        page.locator('#seed').fill('515')
        page.locator('#world').select_option("shared_error")
        click("Run study")
        expect(page.locator('#status')).to_contain_text("seed 515")
        first=page.locator("#out").inner_text()
        click("Run study")
        expect(page.locator('#status')).to_contain_text("seed 515")
        assert first==page.locator("#out").inner_text()
        layout('eval')
        page.set_viewport_size({'width':320,'height':800})
        layout('eval-mobile')
        assert not errors,errors
        browser.close()
    return dict(engine=engine,layout=measures,errors=errors,dropped_reply=True,saved=1,lab_repeat=True)

if __name__=='__main__':
    name=sys.argv[1] if len(sys.argv)>1 else 'chromium'
    if name not in ('chromium','webkit'):raise ValueError('Choose chromium or webkit')
    with TemporaryDirectory() as d,service(Path(d)/"app.sqlite") as http:
        print(json.dumps(run(str(http.base_url),name),indent=2))
