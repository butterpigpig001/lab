import json
import unittest

from base import AppTest
from playwright.sync_api import expect


VIEWPORTS = ((390, 844), (375, 640), (1280, 900))
PAGES = ('誰有來', '餐點', '付款', '結果')
CONTRAST_SCRIPT = '''() => {
  const rgba = value => { const m=value.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
    const n=m[1].split(',').map(x=>parseFloat(x.trim())); return {r:n[0],g:n[1],b:n[2],a:n.length>3?n[3]:1}; };
  const blend=(fg,bg)=>({r:fg.r*fg.a+bg.r*(1-fg.a),g:fg.g*fg.a+bg.g*(1-fg.a),b:fg.b*fg.a+bg.b*(1-fg.a),a:1});
  const lum=c=>{ const f=x=>{x/=255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4}; return .2126*f(c.r)+.7152*f(c.g)+.0722*f(c.b); };
  const ratio=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
  const visible=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)>0&&r.width>0&&r.height>0};
  const els=[...document.querySelectorAll('body *')].filter(e=>visible(e)&&e.childElementCount===0&&e.textContent.trim());
  const out=[];
  for(const e of els){const s=getComputedStyle(e),fg=rgba(s.color);if(!fg)continue;let bg={r:16,g:36,b:58,a:1};
    for(let n=e;n&&n!==document.documentElement;n=n.parentElement){const c=rgba(getComputedStyle(n).backgroundColor);if(c&&c.a>0){bg=blend(c,bg);if(c.a===1)break;}}
    out.push({text:e.textContent.trim().slice(0,28),ratio:ratio(fg,bg)});
  }
  for(const e of document.querySelectorAll('input')){if(!visible(e))continue;const fg=rgba(getComputedStyle(e,'::placeholder').color);if(!fg)continue;
    const bg=rgba(getComputedStyle(e).backgroundColor)||{r:16,g:36,b:58,a:1};out.push({text:`placeholder ${e.id}`,ratio:ratio(fg,bg)});}
  return out;
}'''


def make_state(extreme=False):
    count = 10 if extreme else 3
    members = [{'id': str(i + 1), 'name': ((f'小名{i + 1:02d}甲') * 4) if extreme else f'小名{i + 1}'}
               for i in range(count)]
    item_count = 12 if extreme else 3
    amount = '9999999' if extreme else '320'
    items = [{'id': str(count + i + 1), 'name': f'餐點{i + 1}', 'amount': amount,
              'who': [member['id'] for member in members]} for i in range(item_count)]
    return {
        'date': '12/27', 'members': members, 'items': items, 'service': 'none', 'custom': '',
        'discount': '', 'multi': extreme, 'payer': None,
        'paid': ({'1': '60000000', '2': '59999988'} if extreme else {}),
        'reminders': [], 'nextId': count + item_count + 1,
    }


class LayoutTests(AppTest):
    def test_short_item_viewport_can_scroll_to_save(self):
        self.open_state(make_state())
        self.tab('餐點')
        for width, height in ((844, 390), (320, 454), (375, 568)):
            self.page.set_viewport_size({'width': width, 'height': height})
            self.page.locator('.pages').evaluate('(e) => e.scrollTop = e.scrollHeight')
            box = self.page.locator('#save').bounding_box()
            bottom = self.page.locator('.bottom').bounding_box()
            self.assertLessEqual(box['y'] + box['height'], bottom['y'])
            self.assertEqual(self.page.evaluate('''() => { const r=document.querySelector('#save').getBoundingClientRect();
              return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.id; }'''), 'save')
            self.assertGreaterEqual(self.page.locator('#who').bounding_box()['height'], 48)
            self.assertGreaterEqual(float(self.page.locator('#items').evaluate('(e) => getComputedStyle(e).minHeight.replace("px", "")')), 48)
        self.page.set_viewport_size({'width': 375, 'height': 568})
        self.open_state(make_state(extreme=True))
        self.tab('餐點')
        self.page.locator('.pages').evaluate('(e) => e.scrollTop = e.scrollHeight')
        box = self.page.locator('#save').bounding_box()
        bottom = self.page.locator('.bottom').bounding_box()
        self.assertLessEqual(box['y'] + box['height'], bottom['y'])
        self.assertEqual(self.page.evaluate('''() => { const r=document.querySelector('#save').getBoundingClientRect();
          return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.id; }'''), 'save')
        self.assertGreaterEqual(self.page.locator('#who').bounding_box()['height'], 48)

    def open_state(self, state):
        encoded = json.dumps(json.dumps(state, ensure_ascii=False))
        self.page.add_init_script(f"localStorage.setItem('dinner-split', {encoded})")
        self.open()

    def open_data(self, extreme):
        self.open_state(make_state(extreme))

    def assert_contrast(self, results, label):
        self.assertGreater(len(results), 0, f'{label} visible text inspected')
        for item in results:
            self.assertGreaterEqual(item['ratio'], 4.5, f"{label} contrast {item['ratio']:.2f}: {item['text']}")

    @staticmethod
    def overlaps(a, b):
        return (a['x'] < b['x'] + b['width'] and a['x'] + a['width'] > b['x'] and
                a['y'] < b['y'] + b['height'] and a['y'] + a['height'] > b['y'])

    def assert_inside(self, box, width, height, label):
        self.assertIsNotNone(box, label)
        self.assertGreater(box['width'], 0, label)
        self.assertGreater(box['height'], 0, label)
        self.assertGreaterEqual(box['x'], -0.5, label)
        self.assertGreaterEqual(box['y'], -0.5, label)
        self.assertLessEqual(box['x'] + box['width'], width + 0.5, label)
        self.assertLessEqual(box['y'] + box['height'], height + 0.5, label)

    def assert_touch_targets(self, locator, label):
        count = locator.count()
        self.assertGreater(count, 0, f'{label} controls inspected')
        for index in range(count):
            box = locator.nth(index).bounding_box()
            self.assertIsNotNone(box, f'{label} control {index}')
            self.assertGreaterEqual(box['width'], 44, f'{label} control {index} width')
            self.assertGreaterEqual(box['height'], 44, f'{label} control {index} height')

    def assert_input_sizes(self, locator, label):
        count = locator.count()
        self.assertGreater(count, 0, f'{label} inputs inspected')
        for index in range(count):
            size = locator.nth(index).evaluate('(e)=>parseFloat(getComputedStyle(e).fontSize)')
            self.assertGreaterEqual(size, 16, f'{label} input {index} font size')

    def test_layout_accessibility_matrix(self):
        p = self.page
        for extreme, data_name in ((False, '一般三人三道'), (True, '極端十人十二道')):
            with self.subTest(data=data_name):
                self.open_data(extreme)
                member_names = p.locator('#who button').all_text_contents()
                self.assertEqual(len(member_names), 10 if extreme else 3, 'seeded member count inspected')
                self.assertEqual(p.locator('#items .item-row').count(), 12 if extreme else 3,
                                 'seeded item count inspected')
                self.assertEqual(p.locator('#total').inner_text(), '119,999,988' if extreme else '960')
                if extreme:
                    self.assertTrue(all(len(name) == 20 for name in member_names), '20 character names inspected')
                for width, height in VIEWPORTS:
                    p.set_viewport_size({'width': width, 'height': height})
                    for page_name in PAGES:
                        with self.subTest(data=data_name, viewport=f'{width}x{height}', page=page_name):
                            self.tab(page_name)
                            state = p.evaluate('''() => {
                              const current = document.querySelector('section:not([hidden])');
                              const r = e => { const b=e.getBoundingClientRect(); return {x:b.x,y:b.y,width:b.width,height:b.height}; };
                              return {doc: document.documentElement.scrollWidth, inner: innerWidth,
                                pageScroll: current.scrollWidth, pageClient: current.clientWidth,
                                app: r(document.querySelector('.app')), nav: r(document.querySelector('nav')),
                                total: r(document.querySelector('#total')), main: r(document.querySelector('#main')),
                                bottom: r(document.querySelector('.bottom')),
                                pad: [...document.querySelectorAll('#pad button')].map(r)};
                            }''')
                            self.assertLessEqual(state['doc'], state['inner'])
                            self.assertLessEqual(state['pageScroll'], state['pageClient'])
                            self.assert_inside(state['nav'], width, height, 'tabs')
                            self.assert_inside(state['total'], width, height, 'total')
                            self.assert_inside(state['main'], width, height, 'main')
                            if width == 1280:
                                self.assertAlmostEqual(state['app']['width'], 480, delta=0.5)
                                self.assertAlmostEqual(state['app']['x'], 400, delta=0.5)
                            if page_name == '餐點':
                                self.assertGreater(len(state['pad']), 0, 'keypad buttons inspected')
                                for key_box in state['pad']:
                                    self.assert_inside(key_box, width, height, 'key')
                                    self.assertLessEqual(key_box['y'] + key_box['height'], state['bottom']['y'] + 0.5)
                                    center = p.evaluate('''({x,y}) => document.elementFromPoint(x,y)?.closest('#pad button') !== null''',
                                                        {'x': key_box['x'] + key_box['width'] / 2,
                                                         'y': key_box['y'] + key_box['height'] / 2})
                                    self.assertTrue(center, 'key center hit target')
                            if width == 375 and height == 640:
                                self.assertLessEqual(state['bottom']['height'], 80)
                                self.assertFalse(self.overlaps(state['total'], state['main']))
                            if page_name == '付款':
                                headings = p.locator('#page-payment h1').all()
                                self.assertEqual(len(headings), 1, 'payment page title inspected')
                                self.assertEqual(headings[0].inner_text(), '誰先付')
                                self.assertEqual(headings[0].evaluate('(e)=>getComputedStyle(e).fontSize'), '26px')
                                self.assertEqual(headings[0].evaluate('(e)=>getComputedStyle(e).fontWeight'), '700')
                                self.assertGreater(p.locator('#page-payment h2').count(), 0, 'payment section heading inspected')
                                self.assertEqual(p.locator('#page-payment h2').first.evaluate('(e)=>getComputedStyle(e).fontSize'), '20px')
                                self.assertEqual(p.locator('#page-payment h2').first.inner_text(), '服務費和折扣')
                                self.assertEqual(p.locator('#page-payment h2').first.evaluate('(e)=>getComputedStyle(e).fontWeight'), '700')
                            if page_name == '結果' and extreme:
                                transfers = p.locator('#transfers')
                                rows = transfers.locator('.transfer-row')
                                self.assertGreater(rows.count(), 0, 'extreme transfer rows inspected')
                                transfer_width = transfers.bounding_box()['width']
                                for index in range(rows.count()):
                                    row = rows.nth(index)
                                    target = row.locator('span').bounding_box()
                                    amount = row.locator('strong').bounding_box()
                                    line_height = float(row.locator('span').evaluate('(e)=>parseFloat(getComputedStyle(e).lineHeight)'))
                                    self.assertGreaterEqual(target['width'], transfer_width * .9,
                                                            f'transfer target width {index}')
                                    self.assertLessEqual(target['height'], line_height * 4 + .5,
                                                         f'transfer target height {index}')
                                    self.assertLessEqual(amount['x'] + amount['width'],
                                                         transfers.bounding_box()['x'] + transfer_width + .5,
                                                         f'transfer amount fits {index}')

    def test_accessibility_controls_and_focus(self):
        p = self.page
        self.open_data(False)
        p.set_viewport_size({'width': 375, 'height': 640})
        for name in PAGES:
            self.tab(name)
            self.assertEqual(p.locator('[aria-current="step"]').count(), 1, f'{name} current tab')
            if name == '餐點':
                self.assertGreater(p.locator('#who button').count(), 0, 'member buttons inspected')
                self.assertEqual(p.locator('#who button:not([aria-pressed])').count(), 0, 'member pressed states inspected')
                p.locator('#who button').first.focus()
                p.keyboard.press('Enter')
                self.assertTrue(p.locator('#who button').first.evaluate('(e)=>e.matches(":focus")'))
                p.locator('#dish-name').fill('牛排'); p.locator('#dish-name').focus(); p.keyboard.press('x')
                self.assertTrue(p.locator('#dish-name').evaluate('(e)=>e.matches(":focus")'))
                p.locator('#pad button[data-key="1"]').focus(); p.keyboard.press('Enter')
                self.assertTrue(p.locator('#pad button[data-key="1"]').evaluate('(e)=>e.matches(":focus")'))
            elif name == '付款':
                p.locator('#payer button').first.focus(); p.keyboard.press('Enter')
                self.assertTrue(p.locator('#payer button').first.evaluate('(e)=>e.matches(":focus")'))
                p.locator('#multi').click()
                p.locator('#service button').nth(2).click()
                self.assertGreater(p.locator('#payer button').count(), 0, 'payer buttons inspected')
                self.assertGreater(p.locator('#service button').count(), 0, 'service buttons inspected')
                self.assertGreater(p.locator('#paid-fields input:visible').count(), 0, 'multi-payer inputs inspected')
                self.assertTrue(p.locator('#custom:visible').is_visible(), 'custom service input inspected')
                self.assertEqual(p.locator('#payer button:not([aria-pressed])').count(), 0, 'payer pressed states inspected')
                self.assertEqual(p.locator('#service button:not([aria-pressed])').count(), 0, 'service pressed states inspected')
                p.locator('#service button').nth(2).focus(); p.keyboard.press('Enter')
                self.assertTrue(p.locator('#service button').nth(2).evaluate('(e)=>e.matches(":focus")'))
                p.locator('#multi').focus(); p.keyboard.press('Enter')
                self.assertTrue(p.locator('#multi').evaluate('(e)=>e.matches(":focus")'))
                p.locator('#custom').fill('8')
            elif name == '誰有來':
                p.locator('#new-name').fill('補加成員'); p.locator('#add-member').click()
                self.assertGreater(p.locator('.reminder button:visible').count(), 0, 'reminder buttons inspected')
                p.locator('#new-name').fill(''); p.locator('#new-name').focus(); p.keyboard.press('Enter')
                self.assertTrue(p.locator('#new-name').evaluate('(e)=>e.matches(":focus")'))

            page_controls = p.locator('button:visible, input:visible')
            self.assertGreater(page_controls.count(), 0, f'{name} visible controls inspected')
            self.assert_touch_targets(page_controls, f'{name} page')
            page_inputs = p.locator('input:visible')
            if page_inputs.count():
                self.assert_input_sizes(page_inputs, name)
            for index in range(page_controls.count()):
                accessible = page_controls.nth(index).evaluate('''e => e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') ||
                  (e.labels && [...e.labels].map(x=>x.innerText).join(' ').trim()) || e.innerText.trim() || e.getAttribute('placeholder')''')
                self.assertTrue(accessible and accessible.strip(), f'{name} control {index} has accessible name')

            # Start at the last tab so Tab enters the current page content on the next keypress.
            p.get_by_role('navigation', name='頁面').get_by_role('button', name='結果', exact=True).focus()
            expected = p.locator(f'#page-{("members" if name == "誰有來" else "items" if name == "餐點" else "payment" if name == "付款" else "result")} button:visible, '
                                 f'#page-{("members" if name == "誰有來" else "items" if name == "餐點" else "payment" if name == "付款" else "result")} input:visible').count()
            visited = set()
            for _ in range(expected):
                p.keyboard.press('Tab')
                active = p.evaluate('''() => { const e=document.activeElement,s=getComputedStyle(e),page=e.closest('section:not([hidden])');
                  const controls=[...page.querySelectorAll('button,input')].filter(x=>x.getClientRects().length&&getComputedStyle(x).visibility!=='hidden'); return {
                  id:e.id, tag:e.tagName, inPage:!!e.closest('section:not([hidden])'),
                  index:controls.indexOf(e), visible:(s.outline!=='none'&&parseFloat(s.outlineWidth)>=1)||s.boxShadow!=='none'}; }''')
                self.assertTrue(active['inPage'], f'{name} focus stayed in page')
                self.assertTrue(active['visible'], f'{name} focus indicator visible on {active["id"] or active["tag"]}')
                visited.add(active['index'])
            self.assertEqual(len(visited), expected, f'{name} all page focus targets visited')

        # Verify all currently rendered controls, including any generated status or dialog actions, are named.
        controls = p.locator('button:visible, input:visible')
        self.assertGreater(controls.count(), 0, 'named controls inspected')
        for index in range(controls.count()):
            accessible = controls.nth(index).evaluate('''e => e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') ||
              (e.labels && [...e.labels].map(x=>x.innerText).join(' ').trim()) || e.innerText.trim() || e.getAttribute('placeholder')''')
            self.assertTrue(accessible and accessible.strip(), f'control {index} has accessible name')
        self.assertEqual(p.locator('#toast').get_attribute('role'), 'status')

        p.get_by_role('button', name='餐點', exact=True).click()
        p.locator('#items .item-row').first.click()
        selected_buttons = p.locator('#who button[aria-pressed="true"]')
        self.assertGreater(selected_buttons.count(), 0, 'selected member controls inspected')
        while selected_buttons.count():
            selected_buttons.first.click()
        self.assertGreater(p.locator('#save[aria-disabled="true"]').count(), 0, 'missing state inspected')
        self.assertTrue(p.locator('#save').get_attribute('aria-disabled') == 'true')


    def test_toast_and_contrast(self):
        p = self.page
        self.open_data(False)
        p.set_viewport_size({'width': 375, 'height': 640})
        self.tab('餐點')
        p.locator('#items .item-row').first.click()
        p.locator('#delete-item').click()
        self.assertGreater(len(p.locator('#toast').inner_text().strip()), 0, 'toast text inspected')
        toast_contrast = p.evaluate('''() => {
          const rgb=s=>s.match(/[\\d.]+/g).slice(0,3).map(Number);
          const lum=c=>c.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
          const t=document.querySelector('#toast'), fg=lum(rgb(getComputedStyle(t).color)), bg=lum(rgb(getComputedStyle(t).backgroundColor));
          return {text:t.innerText.trim(),ratio:(Math.max(fg,bg)+.05)/(Math.min(fg,bg)+.05)};
        }''')
        self.assertTrue(toast_contrast['text'], 'toast contrast text inspected')
        self.assertGreaterEqual(toast_contrast['ratio'], 4.5, 'toast contrast')
        toast = p.locator('#toast').bounding_box()
        self.assertIsNotNone(toast)
        for selector in ('#pad', '.bottom', 'nav'):
            target = p.locator(selector).bounding_box()
            self.assertIsNotNone(target, selector)
            self.assertFalse(self.overlaps(toast, target), f'toast overlaps {selector}')
        toast_buttons = p.locator('#toast button:visible')
        self.assertGreater(toast_buttons.count(), 0, 'undo toast button inspected')
        for index in range(toast_buttons.count()):
            box = toast_buttons.nth(index).bounding_box()
            self.assertGreaterEqual(box['width'], 44, 'toast button width')
            self.assertGreaterEqual(box['height'], 44, 'toast button height')

        p.get_by_role('button', name='付款', exact=True).click()
        p.locator('#payer button').first.click()
        p.locator('#multi').click()
        p.locator('#service button').nth(2).click()
        p.locator('#custom').fill('8')
        p.locator('#discount').fill('1')
        selected = p.evaluate(CONTRAST_SCRIPT)
        self.assert_contrast(selected, 'selected state')
        self.assertTrue(any(item['text'].startswith('placeholder ') for item in selected), 'placeholder contrast inspected')
        p.get_by_role('button', name='誰有來', exact=True).click()
        p.locator('#new-name').fill('小美'); p.locator('#add-member').click()
        reminder_buttons = p.locator('.reminder button:visible')
        self.assertGreater(reminder_buttons.count(), 0, 'reminder buttons inspected')
        for index in range(reminder_buttons.count()):
            box = reminder_buttons.nth(index).bounding_box()
            self.assertGreaterEqual(box['width'], 44, 'reminder button width')
            self.assertGreaterEqual(box['height'], 44, 'reminder button height')
        p.get_by_role('button', name='清除重來').click()
        dialog_buttons = p.locator('#confirm button:visible')
        self.assertGreater(dialog_buttons.count(), 0, 'dialog buttons inspected')
        for index in range(dialog_buttons.count()):
            box = dialog_buttons.nth(index).bounding_box()
            self.assertGreaterEqual(box['width'], 44, 'dialog button width')
            self.assertGreaterEqual(box['height'], 44, 'dialog button height')
        dialog = p.evaluate(CONTRAST_SCRIPT)
        self.assert_contrast(dialog, 'dialog state')
        self.assertTrue(any('清除' in item['text'] for item in dialog), 'dialog action contrast inspected')
        p.locator('#cancel-clear').click()
        self.tab('餐點')
        p.locator('#items .item-row').first.click()
        selected_buttons = p.locator('#who button[aria-pressed="true"]')
        self.assertGreater(selected_buttons.count(), 0, 'selected member controls inspected')
        while selected_buttons.count():
            selected_buttons.first.click()
        missing = p.evaluate(CONTRAST_SCRIPT)
        self.assert_contrast(missing, 'missing state')
        self.assertTrue(any('先按金額' in item['text'] or '再選誰吃的' in item['text'] for item in missing),
                        'aria-disabled label contrast inspected')

    def test_toast_does_not_cover_page_title(self):
        p = self.page
        self.open_data(False)
        p.set_viewport_size({'width': 375, 'height': 640})
        self.tab('付款')
        p.locator('#payer button').first.click()
        self.tab('誰有來')
        p.locator('#members .remove').last.click()
        for name in ('誰有來', '付款', '結果'):
            with self.subTest(page=name):
                self.tab(name)
                expect(p.locator('#toast')).to_contain_text('已刪除')
                self.assertFalse(self.overlaps(p.locator('#toast').bounding_box(), p.locator('h1:visible').bounding_box()))

    def test_main_label_has_no_orphan_character(self):
        p = self.page
        state = make_state(False)
        state.update(multi=True, paid={'1': '885'})
        self.open_state(state)
        lines = '''() => { const text=document.querySelector('#main').firstChild, range=document.createRange(), rows={};
          for (let i=0;i<text.length;i++) { range.setStart(text,i); range.setEnd(text,i+1);
            const box=range.getBoundingClientRect(); if (box.width) rows[Math.round(box.bottom)]=(rows[Math.round(box.bottom)]||'')+text.data[i]; }
          return Object.values(rows).map(row => row.trim()); }'''
        for width in (375, 390):
            p.set_viewport_size({'width': width, 'height': 844})
            self.assertEqual(self.main_text(), '代墊還差 75 元')
            self.assertEqual(p.evaluate(lines), ['代墊還差 75 元'])
        self.tab('付款')
        p.locator('#paid-1').fill('')
        self.assertEqual(self.main_text(), '代墊還差 960 元')
        self.assertTrue(all(len(row) > 1 for row in p.evaluate(lines)), p.evaluate(lines))

    def test_result_page_contrast(self):
        state = make_state(False)
        state['members'].append({'id': '7', 'name': '沒有餐點的人'})
        state['items'] = [
            {'id': '4', 'name': '餐點一', 'amount': '320', 'who': ['1']},
            {'id': '5', 'name': '餐點二', 'amount': '450', 'who': ['2']},
            {'id': '6', 'name': '餐點三', 'amount': '280', 'who': ['3']},
        ]
        state['payer'] = '1'
        state['nextId'] = 8
        self.open_state(state)
        self.tab('結果')
        transfers = self.page.locator('#transfers .transfer-row')
        self.assertGreater(transfers.count(), 0, 'result transfer rows inspected')
        self.assertTrue(self.page.locator('#shares').inner_text().find('沒有餐點') >= 0,
                        'member without dishes inspected')
        self.assert_contrast(self.page.evaluate(CONTRAST_SCRIPT), 'result page')


if __name__ == '__main__':
    unittest.main()
