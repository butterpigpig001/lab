import unittest
import re
from urllib.parse import parse_qs, urlsplit

from base import AppTest
from playwright.sync_api import expect


MESSAGE = """🍽 12/27 聚餐，共 1,155 元（含服務費 10%）
小明 352｜小華 495｜小美 308

小明先付 1,155
→ 小華給小明 495
→ 小美給小明 308"""


class ResultTest(AppTest):
    def test_bill_check_on_every_page(self):
        self.setup_result()
        for name in ('誰有來', '餐點', '付款', '結果'):
            self.tab(name)
            expect(self.page.locator('#check-bill')).to_be_visible()

    def setup_result(self):
        self.seed(members=[{'id': '1', 'name': '小明'}, {'id': '2', 'name': '小華'}, {'id': '3', 'name': '小美'}],
                  items=[{'id': '4', 'name': '牛排', 'amount': '320', 'who': ['1']},
                         {'id': '5', 'name': '火鍋', 'amount': '450', 'who': ['2']},
                         {'id': '6', 'name': '飲料', 'amount': '280', 'who': ['3']}],
                  service='10', payer='1', nextId=7)
        self.open()
        self.tab('結果')

    def test_full_flow(self):
        self.open()
        self.add('小明', '小華', '小美')
        self.tab('餐點')
        self.dish('320', '小明', name='牛排')
        self.dish('450', '小華', name='火鍋')
        self.dish('280', '小美', name='飲料')
        self.tab('付款')
        self.page.locator('#service').get_by_role('button', name='10%').click()
        self.page.locator('#payer').get_by_role('button', name='小明').click()
        self.page.locator('#main').click()
        expect(self.page.locator('#page-result')).to_be_visible()
        expect(self.page.locator('#transfers')).to_contain_text('小華給小明')
        expect(self.page.locator('#transfers')).to_contain_text('495')
        expect(self.page.locator('#transfers')).to_contain_text('小美給小明')
        expect(self.page.locator('#transfers')).to_contain_text('308')
        expect(self.page.locator('#shares')).to_contain_text('小明')
        expect(self.page.locator('#shares')).to_contain_text('352')
        expect(self.page.locator('#shares')).to_contain_text('小華')
        expect(self.page.locator('#shares')).to_contain_text('小美')
        self.assertEqual(self.main_text(), '分享到 LINE')

    def test_share_line(self):
        self.setup_result()
        self.allow_line = True
        before = self.saved()
        with self.page.expect_popup() as popup_info:
            self.page.locator('#main').click()
        popup = popup_info.value
        popup.wait_for_url(re.compile(r'^https://line\.me/R/share\?text='))
        self.assertEqual(parse_qs(urlsplit(popup.url).query)['text'][0], MESSAGE)
        self.assertEqual(self.saved(), before)

    def test_after_share(self):
        self.setup_result()
        self.allow_line = True
        before = self.saved()
        with self.page.expect_popup() as popup_info:
            self.page.locator('#main').click()
        popup_info.value.close()
        self.assertEqual(self.saved(), before)
        expect(self.page.locator('body')).not_to_contain_text('已分享')
        expect(self.page.locator('body')).not_to_contain_text('已送出')

    def test_copy(self):
        self.setup_result()
        self.context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=f'http://127.0.0.1:{self.port}')
        self.page.locator('#copy').click()
        expect(self.page.locator('#toast')).to_have_text('已複製')
        self.assertEqual(self.page.evaluate('navigator.clipboard.readText()'), MESSAGE)
        self.page.clock.fast_forward(2500)
        expect(self.page.locator('#toast')).to_be_empty()

    def test_copy_rejected(self):
        self.setup_result()
        self.page.evaluate("Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.reject(new Error('denied')) } })")
        self.page.locator('#copy').click()
        expect(self.page.locator('#toast')).to_have_text('這個瀏覽器不能複製，請改用分享到 LINE')
        expect(self.page.locator('#toast')).not_to_contain_text('已複製')

    def test_copy_unsupported(self):
        self.setup_result()
        self.page.evaluate("Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined })")
        self.page.locator('#copy').click()
        expect(self.page.locator('#toast')).to_have_text('這個瀏覽器不能複製，請改用分享到 LINE')
        expect(self.page.locator('#toast')).not_to_contain_text('已複製')

    def test_no_transfer(self):
        self.seed(members=[{'id': '1', 'name': '小明'}, {'id': '2', 'name': '小華'}],
                  items=[{'id': '3', 'name': '餐點', 'amount': '100', 'who': ['1', '2']}],
                  multi=True, paid={'1': '50', '2': '50'}, nextId=4)
        self.open(); self.tab('結果')
        expect(self.page.locator('#transfers')).to_have_text('不用互相轉帳')

    def test_member_without_dish(self):
        self.seed(members=[{'id': '1', 'name': '小明'}, {'id': '2', 'name': '小華'}, {'id': '3', 'name': '小美'}],
                  items=[{'id': '4', 'name': '餐點', 'amount': '100', 'who': ['1', '2']}], payer='1', nextId=5)
        self.open(); self.tab('結果')
        expect(self.page.locator('#shares')).to_contain_text('小美（沒有餐點）')
        expect(self.page.locator('#shares')).to_contain_text('0')
        self.assertEqual(self.main_text(), '分享到 LINE')

    def test_missing(self):
        self.seed(items=[{'id': '3', 'name': '餐點', 'amount': '100', 'who': []}], nextId=4)
        self.open(); self.tab('結果')
        expect(self.page.locator('#pending')).to_have_text('還有 1 道沒選誰吃，補齊後就會算出來。')
        expect(self.page.locator('#transfers')).to_be_empty()
        expect(self.page.locator('#shares-heading')).to_be_hidden()
        expect(self.page.locator('#shares')).to_be_empty()
        expect(self.page.locator('#shares')).to_be_hidden()
        expect(self.page.locator('#copy')).to_be_hidden()
        self.assertNotEqual(self.main_text(), '分享到 LINE')

    def test_share_with_reminder(self):
        self.seed(members=[{'id': '1', 'name': '小明'}, {'id': '2', 'name': '小華'}, {'id': '3', 'name': '小美'}],
                  items=[{'id': '4', 'name': '餐點', 'amount': '100', 'who': ['1', '2']}], payer='1',
                  reminders=[{'memberId': '3', 'itemIds': ['4']}], nextId=5)
        self.open(); self.tab('結果')
        expect(self.page.locator('#pending')).to_be_empty()
        expect(self.page.locator('#shares')).to_contain_text('小明')
        self.assertEqual([self.page.locator('.share-row strong').nth(i).inner_text() for i in range(3)], ['50', '50', '0'])
        self.assertEqual(self.main_text(), '分享到 LINE')

    def test_storage_quota_does_not_block_sharing(self):
        self.page.add_init_script("Object.defineProperty(Storage.prototype, 'setItem', { value() { throw new DOMException('full', 'QuotaExceededError'); } });")
        self.open()
        self.add('甲', '乙')
        self.tab('餐點')
        self.dish('100', '甲', '乙')
        self.tab('付款')
        self.page.locator('#payer').get_by_role('button', name='甲').click()
        self.tab('結果')
        expect(self.page.locator('#main')).to_have_text('分享到 LINE')

