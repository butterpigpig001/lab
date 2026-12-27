import test from 'node:test';
import assert from 'node:assert/strict';
import { calculate, filledItems, formatMoney, isBlankItem, itemLabel, servicePermille } from '../../split.js';
import { makeState } from './fixtures.js';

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
    return seed % max;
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
  }
});
