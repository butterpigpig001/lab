import test from 'node:test';
import assert from 'node:assert/strict';
import {
  addMember, createState, nameError, nextItem, pressKey, removeItem,
  removeMember, setCustom, setDiscount, setItemName, setMulti, setPaid, setPayer,
  setService, stampDate, toggleAll, toggleWho, acceptReminder, dismissReminder, parseState,
} from '../../state.js';
import { makeState } from './fixtures.js';
import { isBlankItem } from '../../split.js';

const M = ['小明', '小華', '小美'];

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
  const truncated = addMember(createState(), '字'.repeat(19) + ' 尾巴');
  assert.equal(truncated.members[0].name, '字'.repeat(19));
  assert.deepEqual(parseState(JSON.stringify(truncated)), truncated);
  const full = addMember(createState(), '字'.repeat(20));
  assert.equal(addMember(full, '字'.repeat(25)), full);
  assert.equal(nameError(full, '字'.repeat(25)), `已經有${'字'.repeat(20)}了，換個名字才分得出來。`);
});

test('孤立 surrogate 名字替換為 replacement character', () => {
  const s = addMember(createState(), '\uD800');
  assert.equal(s.members[0].name, '\uFFFD');
});

test('移除成員', () => {
  const s = makeState({ members: ['小明', '小華'], items: [[320, ['小明']], [600, ['小明', '小華']]],
    payer: '小明', multi: true, paid: { 小明: '920' } });
  const r = removeMember(s, '1');
  assert.deepEqual(r.items.slice(0, 2).map(i => i.who), [[], ['2']]);
  assert.equal(r.items[0].amount, '320');
  assert.deepEqual([r.payer, r.paid, r.multi], [null, {}, false]);
  assert.equal(s.members.length, 2);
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

test('餐點名稱、選人與付款設定不可變更原 state', () => {
  const s = makeState({ members: M });
  const id = s.items[0].id;
  const named = setItemName(s, id, ' 牛排 ');
  assert.equal(named.items[0].name, ' 牛排 ');
  assert.equal(setItemName(named, id, ' 牛排 '), named);
  assert.equal(s.items[0].name, '');
  assert.equal(toggleWho(s, id, '1').items[0].who[0], '1');
  assert.equal(setPayer(s, '1').payer, '1');
  assert.equal(s.items[0].who.length, 0);
});

const two = ['小明', '小華'];
const shared = () => makeState({ members: two, items: [[100, two], [200, two], [300, two]] });
const memberId = (s, name) => s.members.find(m => m.name === name).id;
const reminderCounts = s => s.reminders.map(r => [s.members.find(m => m.id === r.memberId).name, r.itemIds.length]);

test('補加成員時提醒，不自動算進去', () => {
  const s = addMember(shared(), '小美');
  assert.deepEqual(reminderCounts(s), [['小美', 3]]);
  assert.deepEqual(s.items.map(i => i.who.length), [2, 2, 2]);
});

test('一起算與不用', () => {
  const s = addMember(shared(), '小美');
  const yes = acceptReminder(s, memberId(s, '小美'));
  assert.deepEqual([yes.items.map(i => i.who.length), yes.reminders], [[3, 3, 3], []]);
  const no = dismissReminder(s, memberId(s, '小美'));
  assert.deepEqual([no.items, no.reminders], [s.items, []]);
  assert.deepEqual(addMember(no, '阿強').reminders, []);
});

test('連續加入多人，可分別決定', () => {
  let s = addMember(addMember(shared(), '小美'), '阿強');
  assert.deepEqual(reminderCounts(s), [['小美', 3], ['阿強', 3]]);
  s = acceptReminder(s, memberId(s, '小美'));
  assert.deepEqual(reminderCounts(s), [['阿強', 3]]);
});

test('沒有全部平分就不提醒', () => {
  assert.deepEqual(addMember(makeState({ members: M, items: [[100, two]] }), '阿強').reminders, []);
  assert.deepEqual(addMember(makeState({ members: ['小明'], items: [[100, ['小明']]] }), '小華').reminders, []);
});

test('手動改勾選或刪除餐點時，道數減少', () => {
  let s = addMember(addMember(shared(), '小美'), '阿強');
  s = toggleWho(s, '3', '1');
  assert.deepEqual(reminderCounts(s), [['小美', 2], ['阿強', 2]]);
  s = removeItem(s, '4');
  assert.deepEqual(reminderCounts(s), [['小美', 1], ['阿強', 1]]);
  s = toggleAll(s, '5');
  assert.deepEqual(s.reminders, []);
});

test('移除成員時移除提醒', () => {
  const s = addMember(shared(), '小美');
  assert.deepEqual(removeMember(s, memberId(s, '小美')).reminders, []);
});

test('保存的內容可以還原，包含修改函式可產生的部分輸入', () => {
  const s = addMember(shared(), '小美');
  assert.deepEqual(parseState(JSON.stringify(s)), s);
  assert.deepEqual(parseState(JSON.stringify(createState())), createState());
  const dotService = setCustom(s, '.');
  assert.deepEqual(parseState(JSON.stringify(dotService)), dotService);
  const partial = setPaid(setCustom(setPaid(s, '1', ''), '8.'), '2', '1234567890');
  assert.deepEqual(parseState(JSON.stringify(partial)), partial);
  const emptyAdvance = setPaid(partial, '2', '');
  assert.deepEqual(parseState(JSON.stringify(emptyAdvance)), emptyAdvance);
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
