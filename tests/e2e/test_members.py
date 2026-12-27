import unittest

from playwright.sync_api import expect

from base import AppTest


class MemberTests(AppTest):
    def test_remove_clears_stale_name_error(self):
        self.open()
        self.add('甲', '乙')
        field = self.page.locator('#new-name')
        field.fill('甲')
        field.press('Enter')
        expect(self.page.locator('#name-error')).to_be_visible()
        self.page.get_by_role('button', name='移除甲').click()
        expect(self.page.locator('#name-error')).to_be_hidden()

    def test_focus_after_remove_and_reminder(self):
        self.seed(members=[{'id': '1', 'name': '甲'}, {'id': '2', 'name': '乙'}, {'id': '3', 'name': '丙'}],
                  items=[{'id': '4', 'name': '', 'amount': '', 'who': []}], nextId=5)
        self.open()
        self.tab('誰有來')
        self.page.get_by_role('button', name='移除乙').click()
        expect(self.page.get_by_role('button', name='移除丙')).to_be_focused()
        self.page.wait_for_timeout(550)
        self.page.get_by_role('button', name='移除丙').click()
        expect(self.page.get_by_role('button', name='移除甲')).to_be_focused()
        self.page.wait_for_timeout(550)
        self.page.get_by_role('button', name='移除甲').click()
        expect(self.page.locator('#title')).to_be_focused()

        for action in ('不用', '一起算'):
            with self.subTest(action=action):
                self.page.evaluate('(value) => localStorage.setItem("dinner-split", JSON.stringify(value))', {
                    'date': '12/27', 'members': [{'id': '1', 'name': '甲'}, {'id': '2', 'name': '乙'}, {'id': '3', 'name': '丙'}],
                    'items': [{'id': '4', 'name': '菜', 'amount': '100', 'who': ['1', '2']}],
                    'service': 'none', 'custom': '', 'discount': '', 'multi': False, 'payer': None,
                    'paid': {}, 'reminders': [{'memberId': '3', 'itemIds': ['4']}], 'nextId': 5,
                })
                self.page.reload()
                self.tab('誰有來')
                self.page.get_by_role('button', name=action).click()
                expect(self.page.locator('#title')).to_be_focused()

    def test_member_form_and_duplicate_error_scroll_into_pages_view(self):
        self.page.set_viewport_size({'width': 390, 'height': 440})
        self.open()
        for i in range(14):
            field = self.page.locator('#new-name')
            field.fill(f'名字{i}')
            field.press('Enter')
            expect(field).to_be_focused()
            box = field.bounding_box()
            pages = self.page.locator('.pages').bounding_box()
            self.assertGreaterEqual(box['y'], pages['y'])
            self.assertLessEqual(box['y'] + box['height'], pages['y'] + pages['height'])
        field.fill('名字0')
        field.press('Enter')
        error = self.page.locator('#name-error').bounding_box()
        pages = self.page.locator('.pages').bounding_box()
        self.assertGreaterEqual(error['y'], pages['y'])
        self.assertLessEqual(error['y'] + error['height'], pages['y'] + pages['height'])

    def test_remove_dblclick_only_once_and_later_remove_works(self):
        self.seed(members=[{'id': '1', 'name': '甲'}, {'id': '2', 'name': '乙'}, {'id': '3', 'name': '丙'}],
                  items=[{'id': '4', 'name': '', 'amount': '', 'who': []}], nextId=5)
        self.open()
        self.assertEqual([member['name'] for member in self.saved()['members']], ['甲', '乙', '丙'])
        before = self.saved()
        self.tab('誰有來')
        self.page.get_by_role('button', name='移除甲').dblclick()
        expect(self.page.locator('#members li')).to_have_count(2)
        self.page.get_by_role('button', name='復原').click()
        expect(self.page.locator('#members li')).to_have_count(3)
        self.assertEqual(self.saved(), before)
        self.page.wait_for_timeout(550)
        self.page.get_by_role('button', name='移除甲').click()
        expect(self.page.locator('#members li')).to_have_count(2)

    def test_dismiss_reminder_dblclick_only_dismisses_one(self):
        self.seed(members=[{'id': '1', 'name': '甲'}, {'id': '2', 'name': '乙'}, {'id': '3', 'name': '丙'}, {'id': '4', 'name': '丁'}],
                  items=[{'id': '5', 'name': '菜', 'amount': '100', 'who': ['1', '2']}],
                  reminders=[{'memberId': '3', 'itemIds': ['5']}, {'memberId': '4', 'itemIds': ['5']}], nextId=6)
        self.open()
        self.tab('誰有來')
        self.page.locator('.reminder').first.get_by_role('button', name='不用').dblclick()
        expect(self.page.locator('.reminder')).to_have_count(1)
        expect(self.page.locator('.reminder')).to_contain_text('丁還沒算進之前全部平分的 1 道')

    def test_first_open(self):
        self.open()
        p = self.page
        expect(p.locator('#page-members')).to_be_visible()
        expect(p.locator('#title')).to_have_text('12/27 聚餐')
        expect(p.locator('#members li')).to_have_count(0)
        expect(p.locator('#total')).to_have_text('0')
        expect(p.locator('#check-bill')).to_be_hidden()
        self.assertEqual(self.main_text(), '至少加入 2 個人')
        self.assertIsNone(self.saved())
        expect(p.locator('#toast')).to_have_css('display', 'flex')

    def test_mobile_fixed_regions_and_toast(self):
        self.page.set_viewport_size({'width': 375, 'height': 640})
        self.open()
        p = self.page
        expect(p.locator('#title')).to_be_visible()
        p.get_by_role('button', name='餐點', exact=True).click()
        expect(p.locator('#title')).to_be_hidden()
        fixed_height = p.locator('nav').bounding_box()['height'] + p.locator('.bottom').bounding_box()['height']
        self.assertLessEqual(fixed_height, 140)
        nav_before = p.locator('nav').bounding_box()
        pages_before = p.locator('.pages').bounding_box()
        p.get_by_role('button', name='誰有來', exact=True).click()
        self.add('小明')
        p.get_by_role('button', name='移除小明').click()
        undo = p.get_by_role('button', name='復原')
        expect(undo).to_be_visible()
        self.assertGreaterEqual(undo.bounding_box()['height'], 44)
        self.assertEqual(p.locator('nav').bounding_box(), nav_before)
        self.assertEqual(p.locator('.pages').bounding_box(), pages_before)

    def test_add_member(self):
        self.open()
        self.add(' 小明 ')
        p = self.page
        expect(p.locator('#members li .name')).to_have_text(['小明'])
        expect(p.locator('#new-name')).to_have_value('')
        expect(p.locator('#new-name')).to_be_focused()
        self.add('  ', '小明')
        expect(p.locator('#members li')).to_have_count(1)
        expect(p.locator('#name-error')).to_have_text('已經有小明了，換個名字才分得出來。')

    def test_reminder(self):
        self.seed()
        self.open()
        self.tab('誰有來')
        self.add('小美', '阿強')
        p = self.page
        expect(p.get_by_text('小美還沒算進之前全部平分的 3 道')).to_be_visible()
        expect(p.get_by_text('阿強還沒算進之前全部平分的 3 道')).to_be_visible()
        before = self.saved()
        p.get_by_role('button', name='一起算').first.click()
        expect(p.get_by_text('小美還沒算進之前全部平分的 3 道')).to_have_count(0)
        expect(p.locator('#toast')).to_contain_text('已把小美算進 3 道')
        saved = self.saved()
        mia_id = next(member['id'] for member in saved['members'] if member['name'] == '小美')
        named_items = [item for item in saved['items'] if item['name']]
        self.assertEqual(len(named_items), 3)
        self.assertTrue(all(mia_id in item['who'] for item in named_items))
        p.get_by_role('button', name='復原').click()
        self.assertEqual(self.saved(), before)
        p.get_by_role('button', name='不用').nth(1).click()
        expect(p.get_by_text('阿強還沒算進之前全部平分的 3 道')).to_have_count(0)
        self.assertTrue(all(len(item['who']) == 2 for item in self.saved()['items'] if item['name']))
        expect(p.get_by_role('button', name='復原')).to_have_count(0)

    def test_undo_member(self):
        self.open()
        self.add('小明', '小華')
        before = self.saved()
        self.page.get_by_role('button', name='移除小明').click()
        expect(self.page.locator('#toast')).to_contain_text('已刪除小明')
        self.page.get_by_role('button', name='復原').click()
        self.assertEqual(self.saved(), before)

    def test_undo_expires(self):
        self.open()
        self.add('小明')
        self.page.get_by_role('button', name='移除小明').click()
        undo = self.page.get_by_role('button', name='復原')
        self.page.clock.fast_forward(7900)
        expect(undo).to_be_visible()
        self.page.clock.fast_forward(200)
        expect(undo).to_have_count(0)

    def test_undo_cancelled_by_change(self):
        self.open()
        self.add('小明')
        self.page.get_by_role('button', name='移除小明').click()
        self.add('阿強')
        expect(self.page.get_by_role('button', name='復原')).to_have_count(0)
        expect(self.page.locator('#members li .name')).to_have_text(['阿強'])

    def test_reload(self):
        self.open()
        self.add('小明', '小華')
        self.page.reload()
        expect(self.page.locator('#page-items')).to_be_visible()
        expect(self.page.locator('#members li .name')).to_have_text(['小明', '小華'])

    def test_reload_keeps_reminder(self):
        self.seed()
        self.open()
        self.tab('誰有來')
        self.add('小美')
        self.page.reload()
        self.tab('誰有來')
        expect(self.page.get_by_text('小美還沒算進之前全部平分的 3 道')).to_be_visible()

    def test_date_kept_after_midnight(self):
        self.open()
        self.add('小明')
        self.page.clock.fast_forward(6 * 60 * 60 * 1000)
        self.page.reload()
        self.add('小華')
        expect(self.page.locator('#title')).to_have_text('12/27 聚餐')
        self.assertEqual(self.saved()['date'], '12/27')

    def test_corrupt_storage(self):
        self.page.add_init_script("localStorage.setItem('dinner-split', '{')")
        self.open()
        expect(self.page.locator('#members li')).to_have_count(0)
        self.add('小明')
        expect(self.page.locator('#members li .name')).to_have_text(['小明'])

    def test_storage_blocked(self):
        self.page.add_init_script("Object.defineProperty(window, 'localStorage', {get() { throw new DOMException('blocked', 'SecurityError') }})")
        self.open()
        self.add('小明', '小華')
        expect(self.page.locator('#members li .name')).to_have_text(['小明', '小華'])
        self.assertEqual(self.main_text(), '還沒填餐點')

    def test_clear(self):
        self.open()
        self.add('小明', '小華')
        before = self.saved()
        self.page.get_by_role('button', name='清除重來').click()
        self.page.get_by_role('button', name='取消').click()
        self.assertEqual(self.saved(), before)
        self.page.get_by_role('button', name='清除重來').click()
        self.page.keyboard.press('Escape')
        self.assertEqual(self.saved(), before)
        self.page.get_by_role('button', name='清除重來').click()
        self.page.get_by_role('button', name='清除', exact=True).click()
        expect(self.page.locator('#page-members')).to_be_visible()
        expect(self.page.locator('#members li')).to_have_count(0)
        expect(self.page.get_by_role('button', name='復原')).to_have_count(0)
        self.assertIsNone(self.saved())
        self.page.reload()
        self.page.clock.fast_forward(24 * 60 * 60 * 1000)
        self.add('阿強')
        self.assertEqual(self.saved()['date'], '12/28')

    def test_tabs_any_order(self):
        self.open()
        self.tab('付款')
        expect(self.page.locator('#page-payment')).to_be_visible()

    def test_html_name(self):
        self.open()
        self.add('<img src=x>')
        expect(self.page.locator('#members li .name')).to_have_text(['<img src=x>'])
        self.page.get_by_role('button', name='移除<img src=x>').click()
        expect(self.page.locator('#toast')).to_contain_text('已刪除<img src=x>')
        expect(self.page.locator('img')).to_have_count(0)


if __name__ == '__main__':
    unittest.main()
