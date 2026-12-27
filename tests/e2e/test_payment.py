import unittest

from base import AppTest
from playwright.sync_api import expect


class PaymentTest(AppTest):
    def setup_bill(self):
        self.seed(members=[{'id': '1', 'name': '小明'}, {'id': '2', 'name': '小華'}, {'id': '3', 'name': '小美'}],
                  items=[{'id': '4', 'name': '牛排', 'amount': '320', 'who': ['1']},
                         {'id': '5', 'name': '火鍋', 'amount': '450', 'who': ['2']},
                         {'id': '6', 'name': '飲料', 'amount': '280', 'who': ['3']}],
                  service='10', nextId=7)
        self.open()
        self.tab('付款')

    def test_no_default_payer(self):
        self.setup_bill()
        expect(self.page.locator('#payer button[aria-pressed="true"]')).to_have_count(0)
        self.assertEqual(self.main_text(), '還沒選誰先付')

    def test_missing_payer_returns_to_top_and_same_page_preserves_scroll(self):
        self.seed(members=[{'id': str(i), 'name': f'很長名字{i}' * 3} for i in range(1, 11)],
                  items=[{'id': '11', 'name': '餐點', 'amount': '100', 'who': [str(i) for i in range(1, 11)]}], nextId=12)
        self.page.set_viewport_size({'width': 375, 'height': 640})
        self.open(); self.tab('付款')
        self.page.locator('.pages').evaluate('(e) => e.scrollTop = e.scrollHeight')
        self.page.locator('#main').click()
        expect(self.page.locator('#page-payment h1')).to_be_in_viewport()
        self.assertGreaterEqual(self.page.locator('#payer').evaluate('(e) => e.getBoundingClientRect().top'), 0)
        self.page.locator('.pages').evaluate('(e) => e.scrollTop = e.scrollHeight')
        old = self.page.locator('.pages').evaluate('(e) => e.scrollTop')
        self.tab('付款')
        self.assertEqual(self.page.locator('.pages').evaluate('(e) => e.scrollTop'), old)

    def test_switch_to_result_resets_pages_scroll(self):
        members = [{'id': str(i), 'name': f'人{i}'} for i in range(1, 7)]
        self.seed(members=members, items=[{'id': '7', 'name': '餐點', 'amount': '600', 'who': [str(i) for i in range(1, 7)]}], nextId=8)
        self.page.set_viewport_size({'width': 375, 'height': 640})
        self.open(); self.tab('付款'); self.page.locator('#multi').click()
        for i in range(1, 7):
            self.page.locator(f'#paid-{i}').fill('100')
        self.page.locator('.pages').evaluate('(e) => e.scrollTop = e.scrollHeight')
        self.page.locator('#main').click()
        expect(self.page.locator('#page-result h1')).to_be_in_viewport()
        self.assertEqual(self.page.locator('.pages').evaluate('(e) => e.scrollTop'), 0)

    def test_discount_leading_zero_survives_reload(self):
        self.setup_bill()
        self.page.locator('#discount').press_sequentially('05')
        expect(self.page.locator('#discount')).to_have_value('5')
        self.assertEqual(self.saved()['discount'], '5')
        before = self.saved()
        count = self.page.locator('#members li').count()
        self.page.reload()
        self.assertEqual(self.page.locator('#members li').count(), count)
        self.assertEqual(self.saved()['items'], before['items'])

    def test_prefill_follows_total(self):
        self.seed(items=[{'id': '3', 'name': '餐點', 'amount': '600', 'who': ['1', '2']}], nextId=4)
        self.open(); self.tab('付款')
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        self.page.locator('#multi').click()
        expect(self.page.locator('#paid-1')).to_have_value('600')
        self.page.locator('#multi').click()
        self.page.locator('#discount').fill('100')
        self.page.locator('#multi').click()
        expect(self.page.locator('#paid-1')).to_have_value('500')

    def test_reselecting_service_keeps_undo(self):
        self.setup_bill()
        self.tab('誰有來'); self.page.get_by_role('button', name='移除小華').click()
        self.tab('付款'); self.page.locator('#service').get_by_role('button', name='10%').click()
        expect(self.page.get_by_role('button', name='復原')).to_be_visible()

    def test_large_paid_amount(self):
        self.seed(items=[{'id': '4', 'name': '甲', 'amount': '9999999', 'who': ['1']},
                         {'id': '5', 'name': '乙', 'amount': '9999999', 'who': ['2']}], nextId=6)
        self.open(); self.tab('付款')
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        self.page.locator('#multi').click()
        field = self.page.locator('#paid-1')
        expect(field).to_have_value('19999998')
        field.focus(); self.page.keyboard.press('End'); self.page.keyboard.press('Backspace'); self.page.keyboard.type('8')
        expect(field).to_have_value('19999998')

    def test_multi_hides_payer_buttons(self):
        self.setup_bill(); self.page.locator('#multi').click()
        expect(self.page.locator('#payer')).to_be_hidden()
        self.page.locator('#multi').click()
        expect(self.page.locator('#payer button').first).to_be_visible()

    def test_no_members(self):
        self.open(); self.tab('付款')
        expect(self.page.locator('#payer')).to_contain_text('先加入名字')

    def test_single_payer(self):
        self.setup_bill()
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        expect(self.page.locator('#payer button[aria-pressed="true"]')).to_have_text('小明')
        self.assertEqual(self.main_text(), '看結果')

    def test_multi_prefill(self):
        self.setup_bill()
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        self.page.locator('#multi').click()
        expect(self.page.locator('#paid-1')).to_have_value('1155')
        expect(self.page.locator('#paid-2')).to_have_value('')
        self.assertEqual(self.page.locator('#multi').inner_text(), '改成一人付')

    def test_multi_mismatch(self):
        self.setup_bill()
        self.page.locator('#multi').click()
        self.page.locator('#paid-1').fill('500')
        self.page.locator('#paid-2').fill('580')
        self.assertEqual(self.main_text(), '代墊還差 75 元')
        self.page.locator('#paid-2').fill('700')
        self.assertEqual(self.main_text(), '代墊多了 45 元')
        self.page.locator('#paid-2').fill('655')
        self.assertEqual(self.main_text(), '看結果')

    def test_multi_typing_keeps_focus(self):
        self.setup_bill()
        self.page.locator('#multi').click()
        field = self.page.locator('#paid-2')
        field.press_sequentially('655')
        expect(field).to_have_value('655')
        expect(field).to_be_focused()

    def test_field_alignment(self):
        self.setup_bill()
        self.page.locator('#multi').click()
        self.page.locator('#service').get_by_role('button', name='自訂').click()
        fields = ['#paid-1', '#custom', '#discount']
        boxes = [self.page.locator(selector).bounding_box() for selector in fields]
        right_edges = [box['x'] + box['width'] for box in boxes]
        self.assertLessEqual(max(right_edges) - min(right_edges), 4)
        for selector in fields:
            field = self.page.locator(selector)
            unit = field.locator('xpath=following-sibling::span')
            field_box = field.bounding_box()
            unit_box = unit.bounding_box()
            self.assertLessEqual(unit_box['x'] - field_box['x'] - field_box['width'], 12)

    def test_multi_back_to_single(self):
        self.setup_bill()
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        self.page.locator('#multi').click()
        self.page.locator('#multi').click()
        expect(self.page.locator('#payer button[aria-pressed="true"]')).to_have_text('小明')

    def test_multi_hidden(self):
        self.seed(members=[{'id': '1', 'name': '小明'}],
                  items=[{'id': '2', 'name': '牛排', 'amount': '100', 'who': ['1']}], nextId=3)
        self.open()
        self.tab('付款')
        expect(self.page.locator('#multi')).to_be_hidden()
        state = {'date': '12/27', 'members': [{'id': '1', 'name': '小明'}, {'id': '2', 'name': '小華'}],
                 'items': [{'id': '3', 'name': '牛排', 'amount': '200', 'who': ['1', '2']}], 'service': 'none',
                 'custom': '', 'discount': '', 'multi': True, 'payer': None, 'paid': {'1': '100', '2': '100'},
                 'reminders': [], 'nextId': 4}
        import json
        self.page.evaluate("localStorage.setItem('dinner-split', " + json.dumps(json.dumps(state, ensure_ascii=False)) + ")")
        self.page.reload()
        self.tab('付款')
        self.tab('誰有來')
        self.page.get_by_role('button', name='移除小華').click()
        self.tab('付款')
        expect(self.page.locator('#multi')).to_be_hidden()

    def test_service(self):
        self.seed(items=[{'id': '3', 'name': '牛排', 'amount': '1000', 'who': ['1', '2']}], nextId=4)
        self.open()
        self.tab('付款')
        expect(self.page.locator('#service button[aria-pressed="true"]')).to_have_text('無')
        expect(self.page.locator('#custom-row')).to_be_hidden()
        self.page.locator('#service').get_by_role('button', name='自訂').click()
        expect(self.page.locator('#custom-row')).to_be_visible()
        self.page.locator('#service').get_by_role('button', name='10%').click()
        expect(self.page.locator('#custom-row')).to_be_hidden()
        self.page.locator('#service').get_by_role('button', name='自訂').click()
        self.page.locator('#custom').fill('8.5')
        expect(self.page.locator('#total')).to_have_text('1,085')
        self.page.locator('#custom').press_sequentially('5')
        expect(self.page.locator('#custom')).to_have_value('8.5')
        self.page.locator('#custom').fill('100')
        self.page.locator('#custom').press_sequentially('0')
        expect(self.page.locator('#custom')).to_have_value('100')

    def test_discount(self):
        self.seed(items=[{'id': '3', 'name': '牛排', 'amount': '1050', 'who': ['1', '2']}], service='10', nextId=4)
        self.open()
        self.tab('付款')
        field = self.page.locator('#discount')
        field.fill('55')
        expect(self.page.locator('#total')).to_have_text('1,100')
        field.fill('1,000')
        expect(field).to_have_value('1000')
        field.fill('10')
        field.press_sequentially('.5')
        expect(field).to_have_attribute('aria-invalid', 'true')
        expect(field).to_have_value('10.5')
        field.blur()
        expect(field).to_have_value('10')

    def test_discount_too_much(self):
        self.seed(items=[{'id': '3', 'name': '牛排', 'amount': '500', 'who': ['1', '2']}], discount='600', nextId=4)
        self.open()
        self.tab('付款')
        expect(self.page.locator('#total')).to_have_text('0')
        self.assertEqual(self.main_text(), '折扣比總計還多')
        expect(self.page.locator('#check-bill')).to_be_hidden()

    def test_reload(self):
        self.setup_bill()
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        self.page.locator('#multi').click()
        self.page.locator('#service').get_by_role('button', name='自訂').click()
        self.page.locator('#custom').fill('8.5')
        self.page.locator('#discount').fill('55')
        self.page.reload()
        self.tab('付款')
        expect(self.page.locator('#multi')).to_have_text('改成一人付')
        expect(self.page.locator('#custom')).to_have_value('8.5')
        expect(self.page.locator('#discount')).to_have_value('55')

    def test_guide_order(self):
        self.page.set_viewport_size({'width': 375, 'height': 553})
        self.open()
        self.assertEqual(self.main_text(), '至少加入 2 個人')
        self.tab('付款')
        self.page.locator('#main').click()
        self.assertEqual(self.page.locator('nav [aria-current="step"]').inner_text(), '誰有來')
        self.add('小明', '小華')
        self.assertEqual(self.main_text(), '還沒填餐點')
        self.tab('付款')
        self.page.locator('#main').click()
        self.assertEqual(self.page.locator('nav [aria-current="step"]').inner_text(), '餐點')
        self.page.locator('#dish-name').fill('牛排')
        self.assertEqual(self.main_text(), '有 1 道沒填金額')
        self.tab('付款')
        self.page.locator('#main').click()
        self.assertEqual(self.page.locator('nav [aria-current="step"]').inner_text(), '餐點')
        expect(self.page.locator('#dish-name')).to_have_value('牛排')
        self.keys('100')
        self.who('小明')
        self.page.locator('#save').click()
        self.page.locator('#dish-name').fill('火鍋')
        self.keys('200')
        self.who('小華')
        self.page.locator('#save').click()
        self.page.locator('#items').get_by_role('button', name='牛排').click()
        self.who('小明')
        self.page.locator('#items').get_by_role('button', name='火鍋').click()
        self.who('小華')
        self.assertEqual(self.main_text(), '還有 2 道沒選誰吃')
        self.tab('付款')
        self.page.locator('#main').click()
        self.assertEqual(self.page.locator('nav [aria-current="step"]').inner_text(), '餐點')
        expect(self.page.locator('#dish-name')).to_have_value('牛排')
        self.who('小明')
        self.page.locator('#items').get_by_role('button', name='火鍋').click()
        self.who('小華')
        self.tab('誰有來')
        self.add(*(f'新成員{i}' + '甲' * 12 for i in range(18)))
        self.tab('付款')
        self.page.locator('#discount').fill('500')
        self.assertEqual(self.main_text(), '折扣比總計還多')
        self.assertGreater(self.page.locator('#discount').bounding_box()['y'] + self.page.locator('#discount').bounding_box()['height'],
                           self.page.locator('.pages').bounding_box()['y'] + self.page.locator('.pages').bounding_box()['height'])
        self.tab('誰有來')
        self.page.locator('#main').click()
        self.assertEqual(self.page.locator('nav [aria-current="step"]').inner_text(), '付款')
        expect(self.page.locator('#discount')).to_be_in_viewport()
        self.page.locator('#discount').fill('0')
        self.assertEqual(self.main_text(), '還沒選誰先付')
        self.tab('誰有來')
        self.page.locator('#main').click()
        self.assertEqual(self.page.locator('nav [aria-current="step"]').inner_text(), '付款')
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        self.assertEqual(self.main_text(), '看結果')
        self.page.locator('#main').click()
        self.assertEqual(self.page.locator('nav [aria-current="step"]').inner_text(), '結果')


if __name__ == '__main__':
    unittest.main()
