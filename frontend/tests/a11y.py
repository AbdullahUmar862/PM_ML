"""WCAG 2.1 A/AA audit (axe-core) of every page x theme x language, plus keyboard and reflow checks.
Run: npm run build:single && pip install playwright && playwright install chromium && python tests/a11y.py"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

root = pathlib.Path(__file__).resolve().parent.parent
url = (root / 'dist-single' / 'index.html').as_uri()
axe = (root / 'node_modules/axe-core/axe.min.js').read_text()
problems, runs = [], 0

with sync_playwright() as p:
    b = p.chromium.launch()
    for lang in ('en', 'ur'):
        for theme in ('light', 'dark', 'contrast'):
            for table in (False, True):
                for width in (1280, 320):
                    ctx = b.new_context(viewport={'width': width, 'height': 900})
                    s = json.dumps(dict(lang=lang, theme=theme, tableView=table))
                    ctx.add_init_script(f"localStorage.setItem('pm25-a11y-settings', {json.dumps(s)})")
                    pg = ctx.new_page()
                    errors = []
                    pg.on('pageerror', lambda e: errors.append(str(e)))
                    pg.route('**/tile.openstreetmap.org/**', lambda r: r.abort())
                    for route in ('home', 'map', 'trends', 'data', 'about'):
                        tag = f'{route}/{lang}/{theme}/table={table}/{width}px'
                        pg.goto(f'{url}#/{route}')
                        pg.wait_for_selector('main section, .map-shell')
                        if route == 'about':
                            btn = pg.locator('[aria-controls=tools]')
                            if btn.get_attribute('aria-expanded') == 'false': btn.click()
                        pg.add_script_tag(content=axe)
                        r = pg.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']})")
                        runs += 1
                        for v in r['violations']:
                            problems.append(f"{tag}: {v['id']} ({v['impact']}) {[n['target'] for n in v['nodes'][:3]]}")
                        over = pg.evaluate('document.documentElement.scrollWidth - innerWidth')
                        if over > 1: problems.append(f'{tag}: horizontal overflow {over}px')
                    problems += [f'{lang}/{theme}: JS error {e}' for e in errors]
                    ctx.close()

    # Keyboard behaviour
    pg = b.new_page(viewport={'width': 1280, 'height': 900})
    pg.route('**/tile.openstreetmap.org/**', lambda r: r.abort())
    pg.goto(url); pg.wait_for_selector('.hero')
    def check(name, ok):
        print(('PASS ' if ok else 'FAIL ') + name)
        if not ok: problems.append(name)
    active = lambda expr: pg.evaluate('document.activeElement.' + expr)
    pg.keyboard.press('Tab')
    check('first Tab reaches skip link', active('textContent') == 'Skip to main content')
    pg.keyboard.press('Enter')
    check('skip link moves focus to main', active('id') == 'main')
    pg.keyboard.press('Alt+Shift+A'); pg.wait_for_timeout(100)
    check('Alt+Shift+A opens settings and focuses inside', pg.locator('#tools').is_visible() and pg.evaluate("!!document.activeElement.closest('#tools')"))
    pg.locator('#tool-reduceMotion').click()
    check('focus stays on switch', active('id') == 'tool-reduceMotion')
    pg.keyboard.press('Escape')
    check('Escape closes settings and returns focus', not pg.locator('#tools').is_visible() and active("getAttribute('aria-controls')") == 'tools')
    pg.locator('nav a[href="#/map"]').click(); pg.wait_for_selector('.pin'); pg.wait_for_timeout(300)
    check('focus moves to new page heading', active('tagName') == 'H1')
    check('reduce motion disables playback', pg.get_by_role('button', name='Play last 30 days').is_disabled())
    pg.locator('.pin[aria-label^="Karachi"]').focus(); pg.keyboard.press('Enter')
    check('Enter on marker selects district', pg.locator('.selected select').input_value() == 'karachi')
    check('focus stays on marker', active("getAttribute('aria-label')").startswith('Karachi'))
    pg.locator('[aria-controls=tools]').click(); pg.get_by_role('button', name='A+ Larger text').click(); pg.reload(); pg.wait_for_selector('.pin')
    check('settings persist after reload', pg.evaluate('document.documentElement.style.fontSize') == '112.5%')
    b.close()

print(f'{runs} axe runs, {len(problems)} problems')
print('\n'.join(problems[:60]))
sys.exit(bool(problems))
