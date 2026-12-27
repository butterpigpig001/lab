# 聚餐分攤 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: 以 `codex-implement add-dinner-split` 逐一執行，一次一個 Task。進度記錄在 `tasks.md`，本檔的 checkbox 只用來標示步驟。

**Goal:** 做出手機優先的單頁網頁：一個人對著帳單逐道輸入，算出誰該給誰多少，再把訊息分享到 LINE。

**Architecture:** `split.js`（計算與訊息）和 `state.js`（狀態修改）是純函式，不碰 DOM、時間與儲存空間；`app.js` 負責 DOM、`localStorage`、計時、LINE 與剪貼簿。每次修改都產生新的 state，再整份保存並重新 render，復原則是換回舊的 state。

**Tech Stack:** HTML、CSS、JavaScript（ES modules）、Node.js 內建 test runner、Python `unittest` + Playwright（Chromium）。

**Spec:** `openspec/changes/add-dinner-split/specs/`（行為）、同目錄的 `design.md`（技術決策）、根目錄的 `DESIGN.md`（外觀與文案）。

## Global Constraints

- 沒有 runtime dependency，不用 framework，不需要 build，不執行 `npm install`。
- 資源一律用相對路徑，必須能在子路徑下運作。
- 使用者輸入只能以 `textContent`、`value` 或 `setAttribute` 放進 DOM；`app.js` 不使用 `innerHTML`、`outerHTML`、`insertAdjacentHTML`。
- 除了使用者按下「分享到 LINE」，不發出任何對外請求；不載入網路字型。
- 色彩、字級、尺寸依 `DESIGN.md` 第 4～7 節，色碼一律用該處的 CSS token。
- 畫面文案逐字使用規格的文字，標點也相同。
- 金額顯示使用千分位；欄位內的值不加千分位。
- 不做過場動畫、淺色模式、PWA。
- `prototype/` 只供參考，不修改、不 import。
- 沒有 pytest，不要使用。Playwright 測試不得連到外部網路。

### 資料形狀

所有 Task 共用。State 可直接 `JSON.stringify`，修改函式一律不可變更傳入的 state。

```js
/** 金額與百分比都保存使用者輸入的字串，'' 代表沒填 */
State = {
  date: null | string,             // '12/27'，開始輸入時才決定
  members: [{ id: string, name: string }],
  items: [{ id: string, name: string, amount: string, who: string[] }], // 至少一道，可為空白
  service: 'none' | '10' | 'custom',
  custom: string,                  // '8.5'
  discount: string,
  multi: boolean,                  // true 為多人代墊
  payer: null | string,            // 一人代墊的 member id
  paid: { [memberId]: string },    // 多人代墊
  reminders: [{ memberId: string, itemIds: string[] }],
  nextId: number,                  // 成員與餐點共用；id 為 String(nextId)，用後加 1
}
```

**空白餐點**：`name.trim()`、`amount` 為空，且 `who` 沒有人。空白餐點不算缺漏、不列出、不佔「第 N 道」的編號。

### 規格沒寫明、在此決定的行為

| 情況 | 決定 |
|---|---|
| 已有 6 位數時按 `00` | 會超過 7 位，整個按鍵不生效 |
| 沒有造成改變的操作（例如空白時按 0） | 不算修改：不決定日期，也不取消復原 |
| 按「記好，下一道」、切頁、選取餐點 | 不算修改內容，復原提示保留 |
| 刪除餐點後的輸入區 | 換成空白的下一道，避免接著按數字時改到別道 |
| 重新開啟時的輸入區 | 最後一道未完成就接續；已完成則為空白的下一道 |
| 「一起算」後的提示 | 「已把小美算進 3 道」 |
| 提示訊息 | 一次只顯示一則；8 秒內按複製，複製結果會取代復原提示 |
| 多人代墊帶入後沒改過就切回一人 | 清掉帶入值，下次展開依新的總額重新帶入 |
| 代墊欄位 | 最多 10 位數，因為總額可能超過 7 位數 |
| 全員（至少 2 人）都有吃 | 餐點列表顯示「全部的人」 |

### 指令

| 用途 | 指令 |
|---|---|
| 單元測試 | `npm test` |
| 單一畫面測試檔 | `python3 -m unittest discover -s tests/e2e -p 'test_members.py' -v` |
| 全部畫面測試 | `python3 -m unittest discover -s tests/e2e -v` |

## Review Focus

規格沒有直接寫、但使用者最可能遇到的情況，測試放在括號內的 Task：

1. 用注音輸入菜名時，每次 render 都不能打斷組字或重複文字（Task 6）。
2. 重新開啟時最後一道已完成，接著按數字不能把 320 變成 3205（Task 6）。
3. 多人代墊帶入 1155 後切回一人，總額改成 1,200，再展開時應帶入 1200（Task 3）。
4. 折扣貼上 `1,000` 應為 1000；輸入 `10.5` 不能變成 105（Task 3、7）。
5. 10 位成員、20 字的名字、7 位數金額，在 375 × 640 仍不能橫向溢出或擠掉鍵盤（Task 9）。

---

## 檔案

| 檔案 | 責任 | 建立於 |
|---|---|---|
| `package.json` | `type: module`、`npm test` | Task 1 |
| `split.js` | 總額、分攤、缺漏、轉帳、訊息 | Task 1、2 |
| `state.js` | 建立、修改、驗證 state | Task 3、4 |
| `index.html`、`style.css`、`app.js` | 畫面 | Task 5～8 |
| `.gitignore` | 忽略 `__pycache__/` | Task 5 |
| `tests/unit/fixtures.js` | 組出測試用 state | Task 1 |
| `tests/unit/split.test.js`、`state.test.js` | 單元測試 | Task 1～4 |
| `tests/e2e/base.py` | 靜態伺服器、瀏覽器、共用操作 | Task 5 |
| `tests/e2e/test_*.py` | 每頁一個檔案，另有 `test_layout.py` | Task 5～9 |

---

### Task 1: 總額、分攤與缺漏（tasks.md 1.1）

**Files:**
- Create: `package.json`, `split.js`, `tests/unit/fixtures.js`, `tests/unit/split.test.js`

**Interfaces:**
- Produces（`split.js`）:
  - `isBlankItem(item) → boolean`
  - `filledItems(state) → Item[]`：去掉空白餐點，保留順序
  - `itemLabel(state, item) → string`：`name.trim()`，沒有就是「第 N 道」，N 為 `filledItems` 中的位置
  - `formatMoney(n: number) → string`：`1,155`
  - `servicePermille(state) → number`：無為 0、10% 為 100、8.5% 為 85
  - `calculate(state) → Result`

  ```js
  Result = {
    total: number,          // 不小於 0；資料有缺時也要算出
    permille: number,
    discount: number,
    missing: null | { kind: 'members'|'items'|'amount'|'who'|'discount'|'payer', text: string, itemId?: string },
    rows: [{ id, name, share: number, paid: number, ate: boolean }], // 依成員順序；有缺時為 []
    transfers: [{ from: string, to: string, amount: number }],       // 名字；有缺時為 []，Task 2 才計算
  }
  ```
- Produces（`fixtures.js`）: `makeState({ members, items, ...overrides }) → State`
  - `members: string[]`，id 依序為 `'1'`、`'2'`…
  - `items: [amount: number | '', whoNames: string[], name?: string][]`，id 接在成員之後；省略時為一道空白餐點
  - 其餘欄位預設為 `date: '12/27'`、`service: 'none'`、`custom: ''`、`discount: ''`、`multi: false`、`payer: null`、`paid: {}`、`reminders: []`；`payer` 與 `paid` 以名字指定，由 `makeState` 換成 id；`nextId` 自動算出

- [ ] **Step 1: 建立 `package.json`**

```json
{
  "name": "dinner-split",
  "private": true,
  "type": "module",
  "scripts": { "test": "node --test \"tests/unit/*.test.js\"" }
}
```

- [ ] **Step 2: 建立 fixtures 與失敗的測試**

```js
const M = ['小明', '小華', '小美'];
const BASIC = { members: M, items: [[320, ['小明']], [450, ['小華']], [280, ['小美']]], service: '10', payer: '小明' };
const calc = o => calculate(makeState(o));
const shares = o => calc(o).rows.map(r => r.share);
const one = (amount, o = {}) => ({ members: M, items: [[amount, M]], payer: '小明', ...o });

test('總額', () => {
  assert.equal(calc(BASIC).total, 1155);
  assert.equal(calc(one(105, { service: '10' })).total, 116);
  assert.equal(calc({ ...BASIC, discount: '55' }).total, 1100);
  assert.equal(calc(one(1000, { service: 'custom', custom: '8.5' })).total, 1085);
  assert.equal(calc(one(1000, { service: 'custom', custom: '' })).total, 1000);
  assert.equal(calc(one(1000, { service: 'custom', custom: '8.' })).total, 1080);
});

test('分攤', () => {
  assert.deepEqual(shares(BASIC), [352, 495, 308]);
  assert.deepEqual(shares({ members: M, items: [[600, M], [100, ['小明']]], service: '10', payer: '小明' }), [330, 220, 220]);
  assert.deepEqual(shares(one(100)), [34, 33, 33]);
  assert.deepEqual(shares({ ...BASIC, discount: '55' }), [335, 472, 293]);
});

test('沒有餐點的成員應付 0，也不分零頭', () => {
  const r = calc({ members: ['小美', '小明', '小華', '阿強'], items: [[100, ['小明', '小華', '阿強']]], payer: '小明' });
  assert.deepEqual(r.rows.map(x => [x.share, x.ate]), [[0, false], [34, true], [33, true], [33, true]]);
});

test('總額改變時，一人代墊的金額跟著改變', () => {
  assert.equal(calc(one(1155)).rows[0].paid, 1155);
  assert.equal(calc(one(1200)).rows[0].paid, 1200);
});

test('缺漏的文字與順序', () => {
  const miss = o => { const m = calc(o).missing; return m && [m.kind, m.text]; };
  assert.deepEqual(miss({ members: ['小明'] }), ['members', '至少加入 2 個人']);
  assert.deepEqual(miss({ members: M }), ['items', '還沒填餐點']);
  assert.deepEqual(miss({ members: M, items: [['', [], '牛排'], [100, []]] }), ['amount', '有 1 道沒填金額']);
  assert.deepEqual(miss({ members: M, items: [['', ['小明']]] }), ['amount', '有 1 道沒填金額']);
  assert.deepEqual(miss({ members: M, items: [[100, []], [200, []]], discount: '999' }), ['who', '還有 2 道沒選誰吃']);
  assert.deepEqual(miss(one(500, { discount: '600', payer: null })), ['discount', '折扣比總計還多']);
  assert.deepEqual(miss(one(500, { payer: null })), ['payer', '還沒選誰先付']);
  assert.deepEqual(miss(one(1155, { multi: true, paid: { 小明: '500', 小華: '580' } })), ['payer', '代墊還差 75 元']);
  assert.deepEqual(miss(one(1155, { multi: true, paid: { 小明: '1200' } })), ['payer', '代墊多了 45 元']);
  assert.equal(miss({ ...BASIC, items: [...BASIC.items, ['', []]] }), null);
});

test('缺漏指向第一道有問題的餐點，且總額照算', () => {
  const s = makeState({ members: M, items: [[100, M], [200, []], [300, []]] });
  const r = calculate(s);
  assert.equal(r.missing.itemId, s.items[1].id);
  assert.equal(r.total, 600);
  assert.deepEqual([r.rows, r.transfers], [[], []]);
});

test('折扣過多時總計為 0；剛好為 0 時不需代墊人', () => {
  assert.equal(calc(one(500, { discount: '600' })).total, 0);
  const r = calc(one(500, { discount: '500', payer: null }));
  assert.equal(r.missing, null);
  assert.deepEqual(r.rows.map(x => x.share), [0, 0, 0]);
});

test('餐點名稱與編號', () => {
  const s = makeState({ members: M, items: [[100, M, ' 牛排 '], ['', []], [200, M]] });
  assert.equal(itemLabel(s, s.items[0]), '牛排');
  assert.equal(itemLabel(s, s.items[2]), '第 2 道');
});
```

另寫 `test('加總必等於總額')`：以固定 seed 的 PRNG 產生 500 組資料（2～12 人、1～20 道、金額 1～9,999,999、每道隨機 1 人以上、服務費 0～100% 含一位小數、折扣 0～gross），每組斷言 `missing === null`、`share` 加總等於 `total`、每個 `share >= 0`。

- [ ] **Step 3: 確認失敗**

Run: `npm test`
Expected: FAIL，找不到 `split.js`。

- [ ] **Step 4: 實作 `split.js`**

金額演算法固定如下，不得使用浮點數或容許誤差：

```
gross  = floor((小計 × (1000 + permille) + 500) / 1000)
total  = max(0, gross − discount)
L      = 所有餐點 who.length 的最小公倍數
weight = Σ amount × L / who.length            （每人，BigInt）
share  = total × weight ÷ (小計 × L)          （BigInt 的商；餘數留作排序）
剩餘零頭依餘數由大到小各補 1，餘數相同依成員順序
```

`amount` 缺漏的文字為「有 N 道沒填金額」。`paid` 在一人代墊時，代墊人為 `total`、其他人為 0；`payer` 為 null 時全部為 0。

- [ ] **Step 5: 確認通過**

Run: `npm test`
Expected: 全部 PASS。

- [ ] **Step 6: Commit** — `feat: 新增聚餐總額、分攤與缺漏計算`

---

### Task 2: 轉帳與訊息（tasks.md 1.2）

**Files:**
- Modify: `split.js`, `tests/unit/split.test.js`

**Interfaces:**
- Consumes: Task 1 的 `calculate`、`formatMoney`、`makeState`
- Produces:
  - `calculate` 的 `transfers` 有實際內容
  - `messageText(state, result) → string`：只在 `result.missing === null` 時呼叫
  - `lineShareUrl(text: string) → string`

- [ ] **Step 1: 寫失敗的測試**

```js
const pays = o => calc(o).transfers.map(t => `${t.from}>${t.to} ${t.amount}`);
const text = o => { const s = makeState(o); return messageText(s, calculate(s)); };
const MULTI = { ...BASIC, payer: null, multi: true, paid: { 小明: '500', 小華: '655' } };

test('轉帳方式', () => {
  assert.deepEqual(pays(BASIC), ['小華>小明 495', '小美>小明 308']);
  assert.deepEqual(pays(MULTI), ['小美>小華 160', '小美>小明 148']);
  assert.deepEqual(pays({ ...BASIC, multi: true, paid: { 小明: '352', 小華: '495', 小美: '308' } }), []);
  assert.deepEqual(pays(one(300)), ['小華>小明 100', '小美>小明 100']); // 相同時依成員順序
});

test('一般訊息', () => {
  assert.equal(text(BASIC), [
    '🍽 12/27 聚餐，共 1,155 元（含服務費 10%）',
    '小明 352｜小華 495｜小美 308',
    '',
    '小明先付 1,155',
    '→ 小華給小明 495',
    '→ 小美給小明 308',
  ].join('\n'));
});

test('訊息的各種組合', () => {
  const line = (o, n) => text(o).split('\n')[n];
  assert.equal(line({ ...BASIC, discount: '55' }, 0), '🍽 12/27 聚餐，共 1,100 元（含服務費 10%，已折 55 元）');
  assert.equal(line({ ...BASIC, service: 'none', discount: '55' }, 0), '🍽 12/27 聚餐，共 995 元（已折 55 元）');
  assert.equal(line({ ...BASIC, service: 'none' }, 0), '🍽 12/27 聚餐，共 1,050 元');
  assert.equal(line(one(1000, { service: 'custom', custom: '8.5' }), 0), '🍽 12/27 聚餐，共 1,085 元（含服務費 8.5%）');
  assert.equal(line(MULTI, 3), '小明先付 500、小華先付 655');
});

test('不需轉帳與總額為 0', () => {
  const settled = { ...BASIC, multi: true, paid: { 小明: '352', 小華: '495', 小美: '308' } };
  assert.equal(text(settled).split('\n').slice(3).join('\n'), '小明先付 352、小華先付 495、小美先付 308\n不用互相轉帳');
  assert.equal(text(one(500, { discount: '500', payer: null })),
    '🍽 12/27 聚餐，共 0 元（已折 500 元）\n小明 0｜小華 0｜小美 0\n\n不用互相轉帳');
});

test('LINE 網址解碼後與訊息相同', () => {
  const url = lineShareUrl(text(BASIC));
  assert.ok(url.startsWith('https://line.me/R/share?text='));
  assert.equal(decodeURIComponent(url.split('?text=')[1]), text(BASIC));
});
```

在 Task 1 的 500 組資料測試中，加上斷言：依 `transfers` 付款後每人淨額為 0、每筆 `amount > 0`、筆數不超過人數減 1。

- [ ] **Step 2: 確認失敗** — Run: `npm test`；Expected: 新測試 FAIL。
- [ ] **Step 3: 實作**。每次取淨額最小與最大者（相同取成員順序在前者），轉帳金額為兩者絕對值的較小值，直到全部為 0。服務費百分比由 `permille / 10` 顯示，因此 `8.` 顯示為 `8%`。
- [ ] **Step 4: 確認通過** — Run: `npm test`；Expected: 全部 PASS。
- [ ] **Step 5: Commit** — `feat: 新增轉帳方式與分享訊息`

---

### Task 3: 狀態與修改（tasks.md 2.1）

**Files:**
- Create: `state.js`, `tests/unit/state.test.js`

**Interfaces:**
- Consumes: `isBlankItem`（`split.js`）、`makeState`
- Produces（全部由 `state.js` export）。**沒有造成改變時，必須回傳同一個 state 物件**，`app.js` 靠 `===` 判斷：

| 函式 | 行為 |
|---|---|
| `createState()` | 空白 state，含一道 id 為 `'1'` 的空白餐點，`nextId` 為 2 |
| `stampDate(state, today)` | `date` 為 null 時設為 `today`，否則不變 |
| `nameError(state, raw)` | 重複時回傳「已經有小明了，換個名字才分得出來。」，否則 null |
| `addMember(state, raw)` | 去除前後空白、最多 20 個 code point；空白或重複則不變 |
| `removeMember(state, id)` | 一併移除勾選、`paid`、`payer`；少於 2 人時 `multi` 為 false |
| `setItemName(state, itemId, raw)` | 原樣保存，不 trim、不截斷 |
| `pressKey(state, itemId, key)` | `key` 為 `'0'`～`'9'`、`'00'`、`'back'` |
| `toggleWho(state, itemId, memberId)` | 切換一人 |
| `toggleAll(state, itemId)` | 未全選則全選，已全選則清空；沒有成員則不變 |
| `nextItem(state)` | 最後一道已是空白則不變，否則在最後加一道空白 |
| `removeItem(state, itemId)` | 移除該道，並確保最後一道是空白；該道本身空白則不變 |
| `setService(state, value)` | `'none'`、`'10'`、`'custom'` |
| `setCustom(state, raw)` | 符合 `/^\d{0,3}(\.\d?)?$/` 且不超過 100 才接受 |
| `setDiscount(state, raw)` | 去掉逗號與多餘的開頭 0；含其他字元或超過 7 位則不變 |
| `setPayer(state, memberId)` | 設定代墊人 |
| `setMulti(state, multi, total)` | 見下 |
| `setPaid(state, memberId, raw)` | 與折扣相同的規則，但最多 10 位 |

`setMulti`：
- 切成 true：已選 `payer`、`total > 0`，且 `paid` 沒有任何非空值時，帶入 `{ [payer]: String(total) }`。
- 切成 false：唯一的非空值屬於 `payer` 且等於 `String(total)` 時，清空 `paid`；其他情況保留。

- [ ] **Step 1: 寫失敗的測試**

```js
const amountAfter = (start, ...keys) => {
  let s = makeState({ members: M, items: [[start, []]] });
  const id = s.items[0].id;
  for (const k of keys) s = pressKey(s, id, k);
  return s.items[0].amount;
};

test('金額按鍵', () => {
  assert.equal(amountAfter('', '3', '2', '0'), '320');
  assert.equal(amountAfter('', '00', '5'), '5');
  assert.equal(amountAfter('1234567', '8'), '1234567');
  assert.equal(amountAfter('123456', '00'), '123456');
  assert.equal(amountAfter('320', 'back'), '32');
  assert.equal(amountAfter('3', 'back'), '');
});

test('沒有改變時回傳同一個 state', () => {
  const s = createState();
  assert.equal(pressKey(s, '1', '0'), s);
  assert.equal(pressKey(s, '1', 'back'), s);
  assert.equal(addMember(s, '   '), s);
  assert.equal(nextItem(s), s);
  assert.equal(removeItem(s, '1'), s);
  assert.equal(toggleAll(s, '1'), s);
  assert.equal(setService(s, 'none'), s);
});

test('加入成員', () => {
  const s = addMember(createState(), ' 小明 ');
  assert.deepEqual(s.members, [{ id: '2', name: '小明' }]);
  assert.equal(addMember(s, '小明'), s);
  assert.equal(nameError(s, ' 小明 '), '已經有小明了，換個名字才分得出來。');
  assert.equal(nameError(s, '小華'), null);
  assert.equal(addMember(s, '字'.repeat(25)).members[1].name.length, 20);
});

test('移除成員', () => {
  const s = makeState({ members: ['小明', '小華'], items: [[320, ['小明']], [600, ['小明', '小華']]],
    payer: '小明', multi: true, paid: { 小明: '920' } });
  const r = removeMember(s, '1');
  assert.deepEqual(r.items.slice(0, 2).map(i => i.who), [[], ['2']]);
  assert.equal(r.items[0].amount, '320');
  assert.deepEqual([r.payer, r.paid, r.multi], [null, {}, false]);
  assert.equal(s.members.length, 2); // 不改動傳入的 state
});

test('全部、下一道與刪除', () => {
  let s = makeState({ members: M, items: [[100, ['小明']]] });
  const id = s.items[0].id;
  s = toggleAll(s, id);
  assert.deepEqual(s.items[0].who, ['1', '2', '3']);
  assert.deepEqual(toggleAll(s, id).items[0].who, []);
  s = nextItem(s);
  assert.equal(s.items.length, 2);
  assert.equal(nextItem(s), s);
  const r = removeItem(s, id);
  assert.equal(r.items.length, 1);
  assert.ok(isBlankItem(r.items[0]));
});

test('服務費與折扣的輸入限制', () => {
  const s = makeState({ members: M, service: 'custom', custom: '100', discount: '55' });
  for (const bad of ['1000', '100.5', '101', 'a', '-5']) assert.equal(setCustom(s, bad), s, bad);
  assert.equal(setCustom(setCustom(s, '8.5'), '8.55').custom, '8.5');
  assert.equal(setCustom(s, '').custom, '');
  assert.equal(setDiscount(s, '1,000').discount, '1000');
  assert.equal(setDiscount(s, '007').discount, '7');
  assert.equal(setDiscount(s, '').discount, '');
  for (const bad of ['10.5', '-5', '12345678']) assert.equal(setDiscount(s, bad), s, bad);
});

test('多人代墊的帶入', () => {
  const s = makeState({ members: M, payer: '小明' });
  const open = setMulti(s, true, 1155);
  assert.deepEqual(open.paid, { 1: '1155' });
  assert.deepEqual(setMulti(setMulti(open, false, 1155), true, 1200).paid, { 1: '1200' });
  const edited = setPaid(setPaid(open, '1', '500'), '2', '655');
  assert.deepEqual(setMulti(setMulti(edited, false, 1155), true, 1200).paid, { 1: '500', 2: '655' });
  assert.deepEqual(setMulti(makeState({ members: M }), true, 1155).paid, {});
  assert.deepEqual(setMulti(s, true, 19999998).paid, { 1: '19999998' });
});

test('日期決定後不變', () => {
  const s = stampDate(createState(), '12/27');
  assert.equal(s.date, '12/27');
  assert.equal(stampDate(s, '12/28'), s);
});
```

- [ ] **Step 2: 確認失敗** — Run: `npm test`；Expected: FAIL，找不到 `state.js`。
- [ ] **Step 3: 依上表實作 `state.js`**。`addMember` 對名字使用 `toWellFormed()`，否則不成對的 surrogate 會讓 `encodeURIComponent` 拋錯。
- [ ] **Step 4: 確認通過** — Run: `npm test`；Expected: 全部 PASS。
- [ ] **Step 5: Commit** — `feat: 新增聚餐狀態與修改規則`

---

### Task 4: 補加提醒與保存內容的驗證（tasks.md 2.2）

**Files:**
- Modify: `state.js`, `tests/unit/state.test.js`

**Interfaces:**
- Consumes: Task 3 的所有函式
- Produces:
  - `acceptReminder(state, memberId) → State`：將此人加入提醒中的每一道，移除該則提醒
  - `dismissReminder(state, memberId) → State`：只移除該則提醒
  - `parseState(text: string | null) → State | null`：不合法一律回傳 null，不拋錯、不修補
  - `addMember` 會產生提醒；`toggleWho`、`toggleAll`、`removeItem`、`removeMember` 會更新提醒

**提醒規則**（在加入新成員之前判斷）：一道菜的 `who.length >= 2`，且當時每位成員不是在 `who` 中，就是在該道有未處理的提醒，就列入新成員的 `itemIds`。金額不影響判斷。`itemIds` 為空就不建立提醒。

- `toggleWho`、`toggleAll`：將該道從**所有**提醒移除。
- `removeItem`：同上。`removeMember`：移除此人的提醒。
- 任何提醒的 `itemIds` 變成空的，就移除該則。

- [ ] **Step 1: 寫失敗的測試**

```js
const two = ['小明', '小華'];
const shared = () => makeState({ members: two, items: [[100, two], [200, two], [300, two]] }); // 餐點 id 為 3、4、5
const id = (s, name) => s.members.find(m => m.name === name).id;
const counts = s => s.reminders.map(r => [s.members.find(m => m.id === r.memberId).name, r.itemIds.length]);

test('補加成員時提醒，不自動算進去', () => {
  const s = addMember(shared(), '小美');
  assert.deepEqual(counts(s), [['小美', 3]]);
  assert.deepEqual(s.items.map(i => i.who.length), [2, 2, 2]);
});

test('一起算與不用', () => {
  const s = addMember(shared(), '小美');
  const yes = acceptReminder(s, id(s, '小美'));
  assert.deepEqual([yes.items.map(i => i.who.length), yes.reminders], [[3, 3, 3], []]);
  const no = dismissReminder(s, id(s, '小美'));
  assert.deepEqual([no.items, no.reminders], [s.items, []]);
  assert.deepEqual(addMember(no, '阿強').reminders, []);
});

test('連續加入多人，可分別決定', () => {
  let s = addMember(addMember(shared(), '小美'), '阿強');
  assert.deepEqual(counts(s), [['小美', 3], ['阿強', 3]]);
  s = acceptReminder(s, id(s, '小美'));
  assert.deepEqual(counts(s), [['阿強', 3]]);
});

test('沒有全部平分就不提醒', () => {
  assert.deepEqual(addMember(makeState({ members: M, items: [[100, two]] }), '阿強').reminders, []);
  assert.deepEqual(addMember(makeState({ members: ['小明'], items: [[100, ['小明']]] }), '小華').reminders, []);
});

test('手動改勾選或刪除餐點時，道數減少', () => {
  let s = addMember(addMember(shared(), '小美'), '阿強');
  s = toggleWho(s, '3', '1');
  assert.deepEqual(counts(s), [['小美', 2], ['阿強', 2]]);
  s = removeItem(s, '4');
  assert.deepEqual(counts(s), [['小美', 1], ['阿強', 1]]);
  s = toggleAll(s, '5');
  assert.deepEqual(s.reminders, []);
});

test('移除成員時移除提醒', () => {
  const s = addMember(shared(), '小美');
  assert.deepEqual(removeMember(s, id(s, '小美')).reminders, []);
});

test('保存的內容可以還原', () => {
  const s = addMember(shared(), '小美');
  assert.deepEqual(parseState(JSON.stringify(s)), s);
  assert.deepEqual(parseState(JSON.stringify(createState())), createState());
});

test('損壞的內容會被拒絕', () => {
  for (const t of [null, '', '{', 'null', '[]', '{}', '"x"']) assert.equal(parseState(t), null, String(t));
  const broken = {
    '參照不存在的成員': s => { s.items[0].who = ['99']; },
    '重複勾選': s => { s.items[0].who = ['1', '1']; },
    '代墊人不存在': s => { s.payer = '99'; },
    '代墊金額的成員不存在': s => { s.paid = { 99: '1' }; },
    '提醒的成員不存在': s => { s.reminders[0].memberId = '99'; },
    '提醒的餐點不存在': s => { s.reminders[0].itemIds = ['99']; },
    '金額不是字串': s => { s.items[0].amount = 100; },
    '金額格式不對': s => { s.items[0].amount = '-1'; },
    '服務費選項不對': s => { s.service = '20'; },
    '自訂服務費超過 100': s => { s.custom = '101'; },
    '折扣格式不對': s => { s.discount = '1.5'; },
    '日期格式不對': s => { s.date = '<b>'; },
    '名字空白': s => { s.members[0].name = ' '; },
    '名字重複': s => { s.members[1].name = '小明'; },
    'id 重複': s => { s.items[1].id = s.items[0].id; },
    'nextId 會重複': s => { s.nextId = 1; },
    '沒有餐點': s => { s.items = []; s.reminders = []; },
    '一個人卻是多人代墊': s => { Object.assign(s, makeState({ members: ['小明'] }), { multi: true }); },
    '缺少欄位': s => { delete s.paid; },
  };
  for (const [name, mutate] of Object.entries(broken)) {
    const s = structuredClone(addMember(shared(), '小美'));
    mutate(s);
    assert.equal(parseState(JSON.stringify(s)), null, name);
  }
});
```

- [ ] **Step 2: 確認失敗** — Run: `npm test`；Expected: 新測試 FAIL。
- [ ] **Step 3: 實作**。`parseState` 以整段 `try/catch` 包住解析與檢查；金額格式沿用 Task 3 的規則（餐點為 `''` 或 1～7 位、不以 0 開頭；折扣最多 7 位；代墊最多 10 位）。
- [ ] **Step 4: 確認通過** — Run: `npm test`；Expected: 全部 PASS。
- [ ] **Step 5: Commit** — `feat: 新增補加成員提醒與保存內容驗證`

---

### Task 5: 外框與「誰有來」頁（tasks.md 3.1）

**Files:**
- Create: `index.html`, `style.css`, `app.js`, `.gitignore`, `tests/e2e/base.py`, `tests/e2e/test_members.py`
- Modify: `DESIGN.md`

**Interfaces:**
- Consumes: `split.js` 的 `calculate`、`formatMoney`；`state.js` 的全部函式
- Produces — DOM（後續 Task 與測試依此命名）:

| Selector | 內容 |
|---|---|
| `nav button[data-tab]` | `members`、`items`、`payment`、`result`；目前頁為 `aria-current="step"` |
| `#page-members`、`#page-items`、`#page-payment`、`#page-result` | 四頁，非目前頁加 `hidden`；後三頁先留空 |
| `#toast` | `role="status"`，永遠存在於 DOM，沒有訊息時內容為空且看不見；復原按鈕在其中 |
| `#total`、`#check-bill`、`#main` | 總計、「和帳單一樣嗎？」、主按鈕 |
| `#title` | `12/27 聚餐` |
| `#members`、`#reminders`、`#add-member`、`#new-name`、`#name-error` | 名單（每人一個 `li`，名字在 `.name`）、提醒、表單、輸入框、錯誤 |
| `#clear`、`#confirm` | 「清除重來」、`<dialog>` |

- Produces — `app.js` 內部:
  - `state`、`tab`、`currentId`（正在編輯的餐點）三個 module 變數；後兩者不保存
  - `commit(next, undoText?)`：`next === state` 就不做事；否則關閉現有提示、`stampDate`、保存、`render()`；有 `undoText` 時顯示附「復原」的提示 8 秒
  - `showToast(text)`：一般訊息，2.5 秒
  - `selectNext()`：以 `nextItem` 換到空白的下一道並保存，不關閉提示
  - `render()`：依三個變數更新整個畫面，focus 留在原按鈕，且不重建正在輸入的 input
- Produces — `tests/e2e/base.py`: `class AppTest(unittest.TestCase)`
  - 自動在 `127.0.0.1` 的隨機 port 啟動靜態伺服器，網頁位於 `/dinner/` 子路徑，用來驗證相對路徑
  - 每個測試使用新的 context：390 × 844、`has_touch=True`、`timezone_id='Asia/Taipei'`；`self.page` 在 `goto` 前以 `page.clock.install(time=…)` 設為台灣時間 2026-12-27 19:00
  - 攔截所有非本機請求並記在 `self.external`；`tearDown` 斷言沒有未預期的 page error 與外部請求
  - 方法：`open()`、`tab(name)`（以頁籤文字切換）、`add(*names)`、`saved()`（解析 `localStorage['dinner-split']`）、`seed(**state)`（在開啟前寫入保存內容）、`main_text()`

- [ ] **Step 1: 建立 `.gitignore`（`__pycache__/`）、`base.py` 與失敗的測試**

`test_members.py` 的測試與斷言（`p` 為 `self.page`）：

```python
def test_first_open(self):            # 首次開啟
    self.open()
    expect(p.locator('#page-members')).to_be_visible()
    expect(p.locator('#title')).to_have_text('12/27 聚餐')
    expect(p.locator('#members li')).to_have_count(0)
    expect(p.locator('#total')).to_have_text('0')
    expect(p.locator('#check-bill')).to_be_hidden()
    self.assertEqual(self.main_text(), '至少加入 2 個人')
    self.assertIsNone(self.saved())

def test_add_member(self):            # 加入、空白、重複
    self.open(); self.add(' 小明 ')
    expect(p.locator('#members li .name')).to_have_text(['小明'])
    expect(p.locator('#new-name')).to_have_value('')
    expect(p.locator('#new-name')).to_be_focused()
    self.add('  '); self.add('小明')
    expect(p.locator('#members li')).to_have_count(1)
    expect(p.locator('#name-error')).to_have_text('已經有小明了，換個名字才分得出來。')

def test_reminder(self):              # seed：小明、小華平分 3 道
    self.add('小美', '阿強')
    expect(p.get_by_text('小美還沒算進之前全部平分的 3 道')).to_be_visible()
    expect(p.get_by_text('阿強還沒算進之前全部平分的 3 道')).to_be_visible()
    # 小美按「一起算」：提醒消失、提示「已把小美算進 3 道」、每道 3 人；按「復原」後提醒回來、每道 2 人
    # 阿強按「不用」：提醒消失、分攤不變、沒有復原

def test_undo_member(self):           # 移除小明
    p.get_by_role('button', name='移除小明').click()
    expect(p.locator('#toast')).to_contain_text('已刪除小明')
    p.get_by_role('button', name='復原').click()
    self.assertEqual(self.saved(), before)

def test_undo_expires(self):          # 移除後
    p.clock.fast_forward(7900); expect(undo).to_be_visible()
    p.clock.fast_forward(200);  expect(undo).to_have_count(0)

def test_undo_cancelled_by_change(self):   # 移除小明後加入阿強：復原立即消失，阿強保留

def test_reload(self):                # 加入兩人後重新整理：停在「餐點」，成員還在
def test_reload_keeps_reminder(self): # 有未處理提醒時重新整理：提醒還在
def test_date_kept_after_midnight(self):
    # 12/27 加入小明；時鐘快轉 6 小時後重新整理並加入小華：#title 仍為 12/27 聚餐，saved()['date'] == '12/27'
def test_corrupt_storage(self):       # 保存內容為 '{'：從空白開始，仍可加入成員
def test_storage_blocked(self):       # add_init_script 讓 localStorage 的 getter 拋出 SecurityError：可加入兩人，主按鈕變成「還沒填餐點」
def test_clear(self):
    # 按「清除重來」→「取消」：內容不變；再開啟後按 Esc：內容不變
    # 按「清除」：回到「誰有來」、名單為空、沒有復原；重新整理後仍為空白；跨日後加入成員，日期為新的一天
def test_tabs_any_order(self):        # 沒有餐點時點「付款」：立即顯示 #page-payment
def test_html_name(self):             # 加入 '<img src=x>'：名單與提示逐字顯示，頁面沒有 img 元素
```

註解中的操作與預期都要寫成實際斷言。

- [ ] **Step 2: 確認失敗**

Run: `python3 -m unittest discover -s tests/e2e -p 'test_members.py' -v`
Expected: FAIL，找不到 `index.html`。

- [ ] **Step 3: 實作三個檔案**

- HTML：`lang="zh-Hant-TW"`、`<title>聚餐分攤</title>`、`viewport-fit=cover`、`color-scheme: dark`。輸入框 `#new-name` 為 `maxlength="20"`、`enterkeyhint="done"`、`autocomplete="off"`。
- 版面：整個 App 高 `100dvh`，頁籤與底部列固定，只有中間捲動；底部列加 `env(safe-area-inset-bottom)`。
- 開啟時：`parseState` 失敗就用 `createState()`；讀寫 `localStorage`（包含取得該物件）都放在 `try/catch`。少於 2 人停在 `members`，否則 `items`。最後一道已有金額且已選人時，先 `nextItem`；`currentId` 為最後一道。開啟本身不寫入儲存空間，也不決定日期。
- 復原：保存 `{ state, currentId }`。還原後，目前的 `currentId` 仍存在就保留，否則用保存的值。
- 主按鈕：有缺時顯示 `missing.text` 並切頁（`members` → 誰有來；`items`、`amount`、`who` → 餐點；`discount`、`payer` → 付款），齊全時顯示「看結果」並切到結果頁。
- 確認對話框：「清除 12/27 聚餐的所有內容？」，按鈕為「取消」「清除」。清除時移除 `localStorage` 的 key、清空輸入框與錯誤訊息。
- `#name-error` 使用 `role="alert"`，再次輸入時隱藏。

- [ ] **Step 4: 更新 `DESIGN.md`**

第 3 節「防錯與恢復」加入：

```markdown
- **補加成員**：若已有餐點由當時所有人平分，在名單下方提醒「小美還沒算進之前全部平分的 3 道」，每人一則，附「一起算」與「不用」。不自動加入，處理完才消失，也不阻擋分享；「一起算」可復原 8 秒。
```

第 5 節元件表加入：

```markdown
| 補加提醒 | 17px `--ink` 文字，不填色，以 `--line` 分隔；兩個按鈕同為 `--line` 外框、高至少 44px。不用黃色，因為不是缺漏 |
```

- [ ] **Step 5: 確認通過**

Run: `python3 -m unittest discover -s tests/e2e -p 'test_members.py' -v && npm test`
Expected: 全部 PASS。

- [ ] **Step 6: Commit** — `feat: 新增聚餐分攤的外框與誰有來頁`

---

### Task 6: 「餐點」頁（tasks.md 3.2）

**Files:**
- Modify: `index.html`, `style.css`, `app.js`, `tests/e2e/base.py`
- Create: `tests/e2e/test_items.py`

**Interfaces:**
- Consumes: Task 5 的 `commit`、`selectNext`、`render`、`AppTest`；`filledItems`、`itemLabel`
- Produces — DOM: `#items`（列表，每列為 `button`，目前這道為 `aria-current="true"`）、`#dish-name`、`#amount`、`#who`（`role="group"`，按鈕用 `aria-pressed`）、`#pad`、`#save`
- Produces — `base.py`: `keys('320')`（逐一按畫面按鍵）、`who(*names)`、`dish(amount, *names, name='')`（填完並按「記好，下一道」）

- [ ] **Step 1: 寫失敗的測試** `test_items.py`（除註明外，先加入小明、小華、小美）

| 測試 | 操作 → 斷言 |
|---|---|
| `test_empty` | `#items` 顯示「照著帳單，一道一道按。」；沒有任何名字被選取；`#save` 為「先按金額」 |
| `test_keypad` | 按 3、2、0 → `#amount` 為 `320`、`#total` 為 `320`、「和帳單一樣嗎？」可見；按 ⌫ → `32` |
| `test_no_soft_keyboard` | 按數字鍵後，`document.activeElement` 不是 input |
| `test_physical_keyboard` | 按實體鍵 3、2、0、Backspace → `32`；focus 在 `#dish-name` 時按 7 → 菜名為 `7`、金額不變；開啟清除對話框後按 5、切到付款頁後按 5 → 金額皆不變；Ctrl+1 不輸入 |
| `test_who` | 「全部」→ 三人皆 `aria-pressed="true"`；再按 → 皆為 `false` |
| `test_save_blocked` | 有金額沒選人 → `#save` 為「再選誰吃的」、`aria-disabled="true"`，按下後 `#amount` 不變 |
| `test_save_and_next` | 牛排 320 給小明後按「記好，下一道」→ 列表有「牛排」「小明」「320」；輸入區為空白、金額 0、沒有人被選取 |
| `test_edit_existing` | 點列表的牛排，刪到空後輸入 350 → 列表仍為 1 列、金額 350、`#total` 為 350 |
| `test_labels` | 第 2 道沒有菜名 → 顯示「第 2 道」；三人都有吃 → 顯示「全部的人」；沒選人 → 顯示「還沒選誰吃」 |
| `test_delete_and_undo` | 刪除牛排 → 列表移除、`#total` 更新、輸入區空白、提示「已刪除牛排」；按「復原」→ `saved()` 與刪除前相同。沒有菜名時提示「已刪除 1 道餐點」 |
| `test_undo_cancelled_by_amount` | 刪除後 8 秒內按 5 → 復原立即消失，金額為 `5` |
| `test_delete_blank` | 空白時按「刪這道」→ 沒有提示，`saved()` 不變 |
| `test_removed_member_keeps_dish` | 牛排只給小明，移除小明 → 餐點頁的牛排標示「還沒選誰吃」 |
| `test_reload_incomplete` | 只輸入 320 沒選人，重新整理 → 輸入區仍為 320 |
| `test_reload_complete` | 320 給小明但沒按記好，重新整理後按 5 → 列表為 320 與 5 兩道 |
| `test_reminder_counts_down` | 小美、阿強都有 3 道提醒時，改其中一道的勾選 → 回到「誰有來」，兩則都變成 2 道 |
| `test_ime` | 見下方 |
| `test_focus_kept` | 以鍵盤 focus 名字按鈕並按 Space → `aria-pressed` 改變，focus 仍在同一個名字 |
| `test_html_dish_name` | 菜名輸入 `<img src=x onerror=alert(1)>` → 列表逐字顯示，頁面沒有 img 元素 |

```python
def test_ime(self):
    p.locator('#dish-name').focus()
    cdp = p.context.new_cdp_session(p)
    for text in ('ㄋ', 'ㄋㄧ', 'ㄋㄧㄡ'):
        cdp.send('Input.imeSetComposition', {'text': text, 'selectionStart': len(text), 'selectionEnd': len(text)})
    cdp.send('Input.insertText', {'text': '牛排'})
    expect(p.locator('#dish-name')).to_have_value('牛排')
    expect(p.locator('#dish-name')).to_be_focused()
    expect(p.locator('#items')).to_contain_text('牛排')
```

- [ ] **Step 2: 確認失敗** — Run: `python3 -m unittest discover -s tests/e2e -p 'test_items.py' -v`；Expected: FAIL。
- [ ] **Step 3: 實作餐點頁**
  - 版面依 `DESIGN.md` 的餐點頁圖。`#items` 吃掉剩餘高度並可捲動，最少 48px；其餘部分不捲動。
  - 功能鍵 ⌫ 的 `aria-label` 為「刪一個數字」。`#dish-name` 的 placeholder 為「菜名可不填」、`maxlength="30"`。
  - 沒有成員時，`#who` 顯示「先到「誰有來」加入名字」。
  - `keydown` 只在餐點頁、對話框未開、事件目標不是 input，且沒有按 Ctrl、Meta、Alt 時處理。
  - `#dish-name` 只在值不同時才寫回 `value`，避免打斷組字。
  - 切換目前這道時，將該列捲到可見處；空白的下一道則捲到列表底部。
  - 主按鈕遇到 `missing.itemId` 時，先將 `currentId` 設為該道再切頁。
- [ ] **Step 4: 確認通過** — Run: `python3 -m unittest discover -s tests/e2e -v && npm test`；Expected: 全部 PASS。
- [ ] **Step 5: Commit** — `feat: 新增餐點頁與計算機按鍵`

---

### Task 7: 「付款」頁與缺漏引導（tasks.md 3.3）

**Files:**
- Modify: `index.html`, `style.css`, `app.js`
- Create: `tests/e2e/test_payment.py`

**Interfaces:**
- Consumes: Task 5、6 的 DOM 與 `base.py` 方法
- Produces — DOM: `#payer`（一人時為 `aria-pressed` 按鈕；多人時每人一個 input，以 `<label>` 標示名字）、`#multi`、`#service`（三個 `aria-pressed` 按鈕）、`#custom-row`、`#custom`、`#discount`

- [ ] **Step 1: 寫失敗的測試** `test_payment.py`（除註明外，先輸入小明 320、小華 450、小美 280，服務費 10%）

| 測試 | 操作 → 斷言 |
|---|---|
| `test_no_default_payer` | 沒有代墊人被選取；主按鈕為「還沒選誰先付」 |
| `test_single_payer` | 選小明 → `aria-pressed="true"`，主按鈕為「看結果」 |
| `test_multi_prefill` | 選小明後按「不只一人付」→ 小明欄位為 `1155`，其他為空，按鈕變成「改成一人付」 |
| `test_multi_mismatch` | 小明 500、小華 580 → 主按鈕「代墊還差 75 元」；小華改為 700 → 「代墊多了 45 元」；改為 655 → 「看結果」 |
| `test_multi_typing_keeps_focus` | 在小華欄位以 `press_sequentially('655')` 輸入 → 值為 `655`，focus 仍在該欄 |
| `test_multi_back_to_single` | 按「改成一人付」→ 回到按鈕，小明仍被選取 |
| `test_multi_hidden` | 只有 1 位成員時看不到 `#multi`；多人代墊時移除到剩 1 人 → 回到一人代墊 |
| `test_service` | 預設為「無」；選「自訂」才出現 `#custom`；餐點共 1,000 時輸入 `8.5` → 總計 `1,085`；接著輸入 `5` → 欄位仍為 `8.5`；`100` 後輸入 `0` → 仍為 `100` |
| `test_discount` | 輸入 `55` → 總計 `1,100`；`fill('1,000')` → 欄位為 `1000`；逐字輸入 `10.5` → state 的折扣為 `10`，欄位為 `10.5` 且 `aria-invalid="true"`；`blur` 後欄位為 `10` |
| `test_discount_too_much` | 餐點 500、無服務費、折扣 600 → 總計 `0`，主按鈕「折扣比總計還多」；「和帳單一樣嗎？」隱藏 |
| `test_reload` | 多人代墊、自訂服務費與折扣在重新整理後都還在 |
| `test_guide_order` | 從空白開始依序補齊，每步斷言主按鈕文字與按下後的頁面：至少加入 2 個人 → 誰有來；還沒填餐點 → 餐點；有 1 道沒填金額 → 餐點，載入那道；還有 2 道沒選誰吃 → 餐點，載入第一道；折扣比總計還多 → 付款；還沒選誰先付 → 付款；看結果 → 結果 |

折扣與代墊欄位的無效字元不能立即還原：`10.` 還原成 `10` 後再按 `5`，就會變成 `105`。因此欄位含有數字與逗號以外的字元時，保留使用者輸入的文字、不更新 state，以 `aria-invalid="true"` 與 `--alert` 外框標示，`render()` 也不覆寫；`blur` 時才還原成 state 的值。

- [ ] **Step 2: 確認失敗** — Run: `python3 -m unittest discover -s tests/e2e -p 'test_payment.py' -v`；Expected: FAIL。
- [ ] **Step 3: 實作付款頁**
  - 標題依序為「誰先付」與「服務費和折扣」。沒有成員時顯示「先加入名字」。
  - `#custom` 為 `inputmode="decimal"`，`#discount` 與代墊欄位為 `inputmode="numeric"`，placeholder 皆為 `0`。
  - `#custom` 遇到無效輸入時立即還原為 state 的值（規格「超出範圍」）；超過位數上限的折扣與代墊同樣立即還原。
  - 折扣欄缺漏時，切到付款頁後將 `#discount` 捲到可見處，不自動 focus。
- [ ] **Step 4: 確認通過** — Run: `python3 -m unittest discover -s tests/e2e -v && npm test`；Expected: 全部 PASS。
- [ ] **Step 5: Commit** — `feat: 新增付款頁與缺漏引導`

---

### Task 8: 「結果」頁與分享（tasks.md 3.4）

**Files:**
- Modify: `index.html`, `style.css`, `app.js`
- Create: `tests/e2e/test_result.py`

**Interfaces:**
- Consumes: `messageText`、`lineShareUrl`、`showToast`
- Produces — DOM: `#pending`（缺漏說明）、`#transfers`、`#shares`、`#copy`

- [ ] **Step 1: 寫失敗的測試** `test_result.py`

`MESSAGE` 為 `split-sharing` 規格「一般訊息」的完整六行文字，直接寫在測試中，不呼叫 `messageText`。

| 測試 | 操作 → 斷言 |
|---|---|
| `test_full_flow` | 從空白開始，完全以畫面操作輸入三人、三道菜、10% 服務費與代墊人 → 按「看結果」→ 顯示「小華給小明」`495`、「小美給小明」`308`，以及三人的應付 `352`、`495`、`308`；主按鈕為「分享到 LINE」 |
| `test_share_line` | 以 `context.route('https://line.me/**', …)` 回應空白頁，按「分享到 LINE」→ 新分頁網址以 `https://line.me/R/share?text=` 開頭，解碼後等於 `MESSAGE` |
| `test_after_share` | 關閉新分頁後，`saved()` 不變，頁面沒有「已分享」「已送出」 |
| `test_copy` | 授予 clipboard 權限後按「複製文字」→ 剪貼簿等於 `MESSAGE`，提示「已複製」；2.5 秒後消失 |
| `test_copy_rejected` | `navigator.clipboard.writeText` 改為 reject → 顯示「這個瀏覽器不能複製，請改用分享到 LINE」，沒有「已複製」 |
| `test_copy_unsupported` | `navigator.clipboard` 為 `undefined` → 同上 |
| `test_no_transfer` | 每人代墊等於應付 → 顯示「不用互相轉帳」 |
| `test_member_without_dish` | 小美沒有餐點 → 顯示「小美（沒有餐點）」與 `0`，仍可分享 |
| `test_missing` | 還有 1 道沒選人時開啟結果頁 → 顯示「還有 1 道沒選誰吃，補齊後就會算出來。」；`#transfers`、`#shares` 沒有內容，`#copy` 隱藏，主按鈕不是「分享到 LINE」 |
| `test_share_with_reminder` | 有未處理的補加提醒、其他齊全 → 可看結果，金額依目前勾選的人計算 |

`base.py` 對 `test_share_line` 與 `test_after_share` 必須允許 `line.me`，其他測試仍不允許外部請求。

- [ ] **Step 2: 確認失敗** — Run: `python3 -m unittest discover -s tests/e2e -p 'test_result.py' -v`；Expected: FAIL。
- [ ] **Step 3: 實作結果頁**。標題為「誰給誰多少」；轉帳金額 56px / 300、珊瑚色。分享使用 `window.open(url, '_blank', 'noopener')`，必須在 click handler 中同步呼叫，否則會被手機瀏覽器擋下。
- [ ] **Step 4: 確認通過** — Run: `python3 -m unittest discover -s tests/e2e -v && npm test`；Expected: 全部 PASS。
- [ ] **Step 5: Commit** — `feat: 新增結果頁、LINE 分享與複製`

---

### Task 9: 版面與無障礙檢查（tasks.md 4.1）

**Files:**
- Create: `tests/e2e/test_layout.py`
- Modify: 檢查發現問題時，才修改 `style.css`、`index.html`、`app.js`

**Interfaces:**
- Consumes: 前面所有 Task

- [ ] **Step 1: 寫測試**

以兩組資料執行：**一般**（三人三道）與**極端**（10 位成員、名字各 20 字、12 道餐點、金額 `9999999`、多人代墊）。視窗為 390 × 844、375 × 640、1280 × 900。以 `subTest` 走訪每組資料、視窗與頁面：

| 測試 | 斷言 |
|---|---|
| `test_no_horizontal_overflow` | `document.documentElement.scrollWidth <= innerWidth`；目前頁面的 `scrollWidth <= clientWidth` |
| `test_fixed_areas_visible` | 頁籤、`#total`、`#main` 完整在視窗內；餐點頁的 `#pad` 每個按鍵也完整在視窗內、位於底部列上方，且中心點的 `elementFromPoint` 是該按鍵 |
| `test_toast_does_not_cover` | 刪除餐點後，提示與 `#pad`、底部列、頁籤的矩形沒有重疊 |
| `test_desktop_width` | 1280 寬時，App 寬度為 480px 且左右置中 |
| `test_touch_targets` | 所有可見的 `button` 與 `input` 寬高皆至少 44px，包含提醒、提示與對話框內的按鈕 |
| `test_input_font_size` | 所有 `input` 的字級至少 16px |
| `test_aria` | 恰有一個 `aria-current="step"`；名字、代墊人、服務費按鈕都有 `aria-pressed`；每個 `button` 與 `input` 都有非空的 accessible name；`#toast` 為 `role="status"` |
| `test_focus_visible` | 以 Tab 走過各頁的控制項，每個都有可見的 outline 或等效的 focus 樣式 |
| `test_focus_kept` | 對名字、代墊人、服務費、`#multi`、數字鍵按 Enter 後，focus 仍在同一個控制項 |
| `test_contrast` | 每個可見文字元素的文字色，與最近一層不透明背景色的對比至少 4.5:1；包含 placeholder、已選取、缺漏、`aria-disabled`、提示與對話框狀態 |

- [ ] **Step 2: 執行並修正**

Run: `python3 -m unittest discover -s tests/e2e -p 'test_layout.py' -v`
Expected: 全部 PASS。失敗時修正產品程式碼，不放寬斷言。

- [ ] **Step 3: 完整測試**

Run: `npm test && python3 -m unittest discover -s tests/e2e -v`
Expected: 全部 PASS，沒有 skipped。

- [ ] **Step 4: Commit** — `test: 新增版面與無障礙檢查`

---

## 自動測試無法涵蓋

完成後請使用者在實際手機上確認：開啟 LINE、選群組並送出；iOS Safari 與 Android Chrome 的畫面高度與 safe area；「複製文字」的行為。
