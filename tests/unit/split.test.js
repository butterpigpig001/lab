import test from 'node:test';
import assert from 'node:assert/strict';
import { calculate, filledItems, formatMoney, isBlankItem, itemLabel, lineShareUrl, messageText, servicePermille } from '../../split.js';
import { makeState } from './fixtures.js';

const M = ['小明', '小華', '小美'];
const BASIC = { members: M, items: [[320, ['小明']], [450, ['小華']], [280, ['小美']]], service: '10', payer: '小明' };
const calc = o => calculate(makeState(o));
const shares = o => calc(o).rows.map(r => r.share);
const one = (amount, o = {}) => ({ members: M, items: [[amount, M]], payer: '小明', ...o });
const pays = o => calc(o).transfers.map(t => `${t.from}>${t.to} ${t.amount}`);
const text = o => { const s = makeState(o); return messageText(s, calculate(s)); };
const MULTI = { ...BASIC, payer: null, multi: true, paid: { 小明: '500', 小華: '655' } };

test('轉帳方式', () => {
  assert.deepEqual(pays(BASIC), ['小華>小明 495', '小美>小明 308']);
  assert.deepEqual(pays(MULTI), ['小美>小華 160', '小美>小明 148']);
  assert.deepEqual(pays({ ...BASIC, multi: true, paid: { 小明: '352', 小華: '495', 小美: '308' } }), []);
  assert.deepEqual(pays(one(300)), ['小華>小明 100', '小美>小明 100']);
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

test('工具函式', () => {
  const state = makeState({ members: M, items: [['', []], [0, []], [1, ['小明']]] });
  assert.equal(isBlankItem(state.items[0]), true);
  assert.deepEqual(filledItems(state).map(item => item.id), [state.items[1].id, state.items[2].id]);
  assert.equal(formatMoney(1155), '1,155');
  assert.equal(servicePermille({ service: 'none', custom: '8.5' }), 0);
  assert.equal(servicePermille({ service: '10', custom: '' }), 100);
  assert.equal(servicePermille({ service: 'custom', custom: '8.5' }), 85);
});

test('加總必等於總額', () => {
  let seed = 0x5eed1234;
  const random = max => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return Math.floor(seed / 2 ** 32 * max);
  };
  for (let sample = 0; sample < 500; sample++) {
    const count = 2 + random(11);
    const members = Array.from({ length: count }, (_, i) => `人${i}`);
    const itemCount = 1 + random(20);
    const items = Array.from({ length: itemCount }, () => {
      const amount = 1 + random(9_999_999);
      const who = members.filter(() => random(2));
      if (!who.length) who.push(members[random(count)]);
      return [amount, who];
    });
    const service = random(1001);
    const custom = `${Math.floor(service / 10)}${service % 10 ? `.${service % 10}` : ''}`;
    const gross = Math.floor((items.reduce((sum, item) => sum + item[0], 0) * (1000 + service) + 500) / 1000);
    const state = makeState({ members, items, service: 'custom', custom, discount: String(random(gross + 1)), payer: members[0] });
    const result = calculate(state);
    assert.equal(result.missing, null, `sample ${sample}`);
    assert.equal(result.rows.reduce((sum, row) => sum + row.share, 0), result.total, `sample ${sample}`);
    assert.ok(result.rows.every(row => row.share >= 0), `sample ${sample}`);
    const net = result.rows.map(row => row.paid - row.share);
    for (const transfer of result.transfers) {
      assert.ok(transfer.amount > 0, `sample ${sample}`);
      const from = state.members.findIndex(member => member.name === transfer.from);
      const to = state.members.findIndex(member => member.name === transfer.to);
      net[from] += transfer.amount;
      net[to] -= transfer.amount;
    }
    assert.ok(net.every(value => value === 0), `sample ${sample}`);
    assert.ok(result.transfers.length <= state.members.length - 1, `sample ${sample}`);
  }
});
