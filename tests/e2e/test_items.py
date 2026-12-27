import unittest

from playwright.sync_api import expect

from base import AppTest


class ItemTests(AppTest):
    def setUp(self):
        super().setUp()
        self.open()
        self.add('小明', '小華', '小美')
        self.tab('餐點')

    def test_undo_member_deletion_after_save_keeps_typing_on_blank_item(self):
        self.keys('320')
        self.who('小明')
        self.tab('誰有來')
        self.page.get_by_role('button', name='移除小美').click()
        self.tab('餐點')
        self.page.locator('#save').click()
        self.page.get_by_role('button', name='復原').click()
        self.keys('5')
        expect(self.page.locator('#amount')).to_have_text('5')

    def test_new_item_scrolls_into_list(self):
        state = {'members':[{'id':str(i),'name':n} for i,n in enumerate(['甲','乙','丙'],1)],
                 'items':[{'id':str(i+4),'name':f'菜{i}','amount':'100','who':['1']} for i in range(20)],
                 'date':'12/27','service':'none','custom':'','discount':'','multi':False,'payer':None,'paid':{},'reminders':[],'nextId':24}
        for mode in ('amount', 'name', 'who'):
            with self.subTest(mode=mode):
                if mode == 'amount':
                    self.seed(**state)
                    self.open()
                else:
                    self.page.evaluate('(value) => localStorage.setItem("dinner-split", JSON.stringify(value))', state)
                    self.page.reload()
                self.tab('餐點')
                if mode == 'amount': self.keys('5')
                elif mode == 'name': self.page.locator('#dish-name').fill('牛')
                else: self.who('甲')
                row=self.page.locator('#items .item-row').last; listing=self.page.locator('#items').bounding_box(); box=row.bounding_box()
                self.assertGreaterEqual(box['y'],listing['y']); self.assertLessEqual(box['y']+box['height'],listing['y']+listing['height'])
                self.page.locator('#items').evaluate('(e)=>e.scrollTop=0'); self.keys('6')
                self.assertEqual(self.page.locator('#items').evaluate('(e)=>e.scrollTop'),0)

    def test_empty(self):
        p = self.page
        expect(p.locator('#items')).to_contain_text('照著帳單，一道一道按。')
        expect(p.locator('#who button[aria-pressed="true"]')).to_have_count(0)
        expect(p.locator('#save')).to_have_text('先按金額')

    def test_keypad(self):
        p = self.page
        self.keys('320')
        expect(p.locator('#amount')).to_have_text('320')
        expect(p.locator('#total')).to_have_text('320')
        expect(p.locator('#check-bill')).to_be_visible()
        p.get_by_role('button', name='刪一個數字').click()
        expect(p.locator('#amount')).to_have_text('32')

    def test_no_soft_keyboard(self):
        p = self.page
        self.keys('3')
        self.assertNotEqual(p.evaluate('document.activeElement?.tagName'), 'INPUT')

    def test_physical_keyboard(self):
        p = self.page
        p.keyboard.press('3')
        p.keyboard.press('2')
        p.keyboard.press('0')
        p.keyboard.press('Backspace')
        expect(p.locator('#amount')).to_have_text('32')
        p.locator('#dish-name').focus()
        p.keyboard.press('7')
        expect(p.locator('#dish-name')).to_have_value('7')
        expect(p.locator('#amount')).to_have_text('32')
        p.get_by_role('button', name='誰有來', exact=True).click()
        p.get_by_role('button', name='清除重來').click()
        p.keyboard.press('5')
        expect(p.locator('#amount')).to_have_text('32')
        p.keyboard.press('Escape')
        p.get_by_role('button', name='餐點', exact=True).click()
        p.get_by_role('button', name='付款', exact=True).click()
        p.keyboard.press('5')
        expect(p.locator('#amount')).to_have_text('32')
        p.get_by_role('button', name='餐點', exact=True).click()
        p.locator('body').focus()
        p.keyboard.press('Control+1')
        expect(p.locator('#amount')).to_have_text('32')

    def test_who(self):
        p = self.page
        p.locator('#all').click()
        expect(p.locator('#who button[aria-pressed="true"]')).to_have_count(3)
        p.locator('#all').click()
        expect(p.locator('#who button[aria-pressed="true"]')).to_have_count(0)

    def test_save_blocked(self):
        p = self.page
        self.keys('3')
        expect(p.locator('#save')).to_have_text('再選誰吃的')
        expect(p.locator('#save')).to_have_attribute('aria-disabled', 'true')
        p.locator('#save').dispatch_event('click')
        expect(p.locator('#amount')).to_have_text('3')

    def test_save_and_next(self):
        p = self.page
        self.dish('320', '小明', name='牛排')
        row_text = p.locator('#items .item-row').first.inner_text()
        self.assertIn('牛排', row_text)
        self.assertIn('小明', row_text)
        self.assertIn('320', row_text)
        expect(p.locator('#dish-name')).to_have_value('')
        expect(p.locator('#amount')).to_have_text('0')
        expect(p.locator('#who button[aria-pressed="true"]')).to_have_count(0)

    def test_edit_existing(self):
        p = self.page
        self.dish('320', '小明', name='牛排')
        p.locator('#items').get_by_role('button', name='牛排').click()
        p.get_by_role('button', name='刪一個數字').click(click_count=3)
        self.keys('350')
        expect(p.locator('#items button')).to_have_count(1)
        expect(p.locator('#items')).to_contain_text('350')
        expect(p.locator('#total')).to_have_text('350')

    def test_labels(self):
        p = self.page
        self.dish('10', '小明', name='有名')
        self.dish('20', '小明', '小華', '小美')
        self.keys('30')
        expect(p.locator('#items')).to_contain_text('第 2 道')
        expect(p.locator('#items')).to_contain_text('全部的人')
        expect(p.locator('#items')).to_contain_text('還沒選誰吃')

    def test_blank_middle_item_does_not_skip_label(self):
        p = self.page
        self.dish('10', '小明')
        self.dish('20', '小華')
        self.dish('30', '小美')
        p.locator('#items .item-row').nth(1).click()
        for _ in range(2):
            p.get_by_role('button', name='刪一個數字').click()
        p.get_by_role('group', name='誰吃的').get_by_role('button', name='小華').click()
        expect(p.locator('#items .item-row')).to_have_count(2)
        expect(p.locator('#items .item-row').nth(0)).to_contain_text('第 1 道')
        expect(p.locator('#items .item-row').nth(1)).to_contain_text('第 2 道')

    def test_item_page_horizontal_spacing(self):
        p = self.page
        p.set_viewport_size({'width': 390, 'height': 844})
        first = p.locator('#pad button').first.bounding_box()
        fourth = p.locator('#pad button').nth(3).bounding_box()
        self.assertAlmostEqual(first['x'], 12)
        self.assertAlmostEqual(fourth['x'] + fourth['width'], 378)

    def test_delete_and_undo(self):
        p = self.page
        self.dish('320', '小明', name='牛排')
        p.locator('#items').get_by_role('button', name='牛排').click()
        before = self.saved()
        p.get_by_role('button', name='刪這道').click()
        expect(p.locator('#items')).not_to_contain_text('牛排')
        expect(p.locator('#total')).to_have_text('0')
        expect(p.locator('#dish-name')).to_have_value('')
        expect(p.locator('#toast')).to_contain_text('已刪除牛排')
        p.get_by_role('button', name='復原').click()
        self.assertEqual(self.saved(), before)
        self.dish('5', '小明')
        p.locator('#items .item-row').nth(1).click()
        p.get_by_role('button', name='刪這道').click()
        expect(p.locator('#toast')).to_contain_text('已刪除 1 道餐點')

    def test_undo_cancelled_by_amount(self):
        p = self.page
        self.dish('320', '小明', name='牛排')
        p.locator('#items').get_by_role('button', name='牛排').click()
        p.get_by_role('button', name='刪這道').click()
        expect(p.get_by_role('button', name='復原')).to_be_visible()
        self.keys('5')
        expect(p.get_by_role('button', name='復原')).to_have_count(0)
        expect(p.locator('#amount')).to_have_text('5')
        expect(p.locator('#items')).not_to_contain_text('牛排')

    def test_bottom_height_with_large_total(self):
        p = self.page
        p.set_viewport_size({'width': 375, 'height': 640})
        members = [{'id': str(i + 1), 'name': f'成員{i + 1}'} for i in range(12)]
        items = [{'id': str(i + 13), 'name': f'餐點{i + 1}', 'amount': '9999999', 'who': ['1']}
                 for i in range(12)]
        p.evaluate("localStorage.removeItem('dinner-split')")
        self.seed(members=members, items=items, nextId=25, payer='1')
        p.reload()
        box = p.locator('.bottom').bounding_box()
        self.assertLessEqual(box['height'], 80)
        self.assertEqual(p.locator('#total').inner_text(), '119,999,988')
        total = p.locator('#total').bounding_box()
        main = p.locator('#main').bounding_box()
        self.assertFalse(total['x'] < main['x'] + main['width'] and total['x'] + total['width'] > main['x'] and
                         total['y'] < main['y'] + main['height'] and total['y'] + total['height'] > main['y'],
                         f'total={total}, main={main}, bottom={box}')
        self.assertLessEqual(p.locator('body').evaluate('(el) => el.scrollWidth'), 375)

    def test_delete_blank(self):
        p = self.page
        before = self.saved()
        p.get_by_role('button', name='刪這道').click()
        expect(p.locator('#toast')).to_be_empty()
        self.assertEqual(self.saved(), before)

    def test_removed_member_keeps_dish(self):
        p = self.page
        self.dish('320', '小明', name='牛排')
        p.get_by_role('button', name='誰有來', exact=True).click()
        p.get_by_role('button', name='移除小明').click()
        p.get_by_role('button', name='復原').click()
        p.get_by_role('button', name='誰有來', exact=True).click()
        p.wait_for_timeout(550)
        p.get_by_role('button', name='移除小明').click()
        p.get_by_role('button', name='餐點', exact=True).click()
        expect(p.locator('#items')).to_contain_text('還沒選誰吃')

    def test_reload_incomplete(self):
        p = self.page
        self.keys('320')
        p.reload()
        expect(p.locator('#amount')).to_have_text('320')

    def test_reload_complete(self):
        p = self.page
        self.keys('320')
        self.who('小明')
        p.reload()
        self.keys('5')
        expect(p.locator('#items button')).to_have_count(2)
        self.assertIn('320', ''.join(p.locator('#items .item-row').all_text_contents()))
        self.assertIn('5', ''.join(p.locator('#items .item-row').all_text_contents()))

    def test_reminder_counts_down(self):
        p = self.page
        p.get_by_role('button', name='誰有來', exact=True).click()
        p.evaluate("localStorage.removeItem('dinner-split')")
        self.seed()
        p.reload()
        p.get_by_role('button', name='誰有來', exact=True).click()
        self.add('小美', '阿強')
        p.get_by_role('button', name='餐點', exact=True).click()
        p.locator('#items button').first.click()
        p.get_by_role('group', name='誰吃的').get_by_role('button', name='小明').click()
        p.get_by_role('button', name='誰有來', exact=True).click()
        expect(p.get_by_text('小美還沒算進之前全部平分的 2 道')).to_be_visible()
        expect(p.get_by_text('阿強還沒算進之前全部平分的 2 道')).to_be_visible()

    def test_ime(self):
        p = self.page
        p.locator('#dish-name').focus()
        cdp = p.context.new_cdp_session(p)
        for text in ('ㄋ', 'ㄋㄧ', 'ㄋㄧㄡ'):
            cdp.send('Input.imeSetComposition', {'text': text, 'selectionStart': len(text), 'selectionEnd': len(text)})
        cdp.send('Input.insertText', {'text': '牛排'})
        expect(p.locator('#dish-name')).to_have_value('牛排')
        expect(p.locator('#dish-name')).to_be_focused()
        expect(p.locator('#items')).to_contain_text('牛排')

    def test_enter_blurs_dish_name(self):
        self.page.locator('#dish-name').focus()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('#dish-name')).not_to_be_focused()

    def test_focus_kept(self):
        p = self.page
        p.locator('#who button').first.focus()
        p.keyboard.press('Space')
        expect(p.locator('#who button').first).to_have_attribute('aria-pressed', 'true')
        expect(p.locator('#who button').first).to_be_focused()

    def test_html_dish_name(self):
        p = self.page
        p.locator('#dish-name').fill('<img src=x onerror=alert(1)>')
        self.keys('5')
        self.who('小明')
        expect(p.locator('#items')).to_contain_text('<img src=x onerror=alert(1)>')
        expect(p.locator('img')).to_have_count(0)


if __name__ == '__main__':
    unittest.main()
