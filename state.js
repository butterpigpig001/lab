import { isBlankItem } from './split.js';

export function createState() {
  return {
    date: null,
    members: [],
    items: [{ id: '1', name: '', amount: '', who: [] }],
    service: 'none',
    custom: '',
    discount: '',
    multi: false,
    payer: null,
    paid: {},
    reminders: [],
    nextId: 2,
  };
}

export function stampDate(state, today) {
  if (state.date !== null || state.date === today) return state;
  return { ...state, date: today };
}

const cleanName = raw => String(raw).toWellFormed().trim();

export function nameError(state, raw) {
  const name = cleanName(raw);
  return state.members.some(member => member.name === name)
    ? `已經有${name}了，換個名字才分得出來。`
    : null;
}

export function addMember(state, raw) {
  const name = [...cleanName(raw)].slice(0, 20).join('');
  if (!name || nameError(state, name)) return state;
  const member = { id: String(state.nextId), name };
  return { ...state, members: [...state.members, member], nextId: state.nextId + 1 };
}

export function removeMember(state, id) {
  if (!state.members.some(member => member.id === id)) return state;
  const members = state.members.filter(member => member.id !== id);
  const items = state.items.map(item => item.who.includes(id)
    ? { ...item, who: item.who.filter(memberId => memberId !== id) }
    : item);
  const paid = { ...state.paid };
  delete paid[id];
  const payer = state.payer === id ? null : state.payer;
  const multi = members.length < 2 ? false : state.multi;
  return { ...state, members, items, paid, payer, multi };
}

export function setItemName(state, itemId, raw) {
  const index = state.items.findIndex(item => item.id === itemId);
  if (index < 0 || state.items[index].name === raw) return state;
  const items = state.items.slice();
  items[index] = { ...items[index], name: raw };
  return { ...state, items };
}

export function pressKey(state, itemId, key) {
  const index = state.items.findIndex(item => item.id === itemId);
  if (index < 0) return state;
  const item = state.items[index];
  let amount;
  if (key === 'back') {
    if (item.amount === '') return state;
    amount = item.amount.slice(0, -1);
  } else if (/^(?:[0-9]|00)$/.test(key)) {
    const digits = item.amount === '' && key === '00' ? '' : item.amount + key;
    const normalized = digits.replace(/^0+/, '');
    if (normalized.length > 7) return state;
    amount = normalized;
  } else {
    return state;
  }
  if (amount === item.amount) return state;
  const items = state.items.slice();
  items[index] = { ...item, amount };
  return { ...state, items };
}

export function toggleWho(state, itemId, memberId) {
  if (!state.members.some(member => member.id === memberId)) return state;
  const index = state.items.findIndex(item => item.id === itemId);
  if (index < 0) return state;
  const item = state.items[index];
  const who = item.who.includes(memberId)
    ? item.who.filter(id => id !== memberId)
    : [...item.who, memberId];
  const items = state.items.slice();
  items[index] = { ...item, who };
  return { ...state, items };
}

export function toggleAll(state, itemId) {
  if (state.members.length === 0) return state;
  const index = state.items.findIndex(item => item.id === itemId);
  if (index < 0) return state;
  const item = state.items[index];
  const allSelected = state.members.every(member => item.who.includes(member.id));
  const who = allSelected ? [] : state.members.map(member => member.id);
  if (who.length === item.who.length && who.every((id, i) => id === item.who[i])) return state;
  const items = state.items.slice();
  items[index] = { ...item, who };
  return { ...state, items };
}

const blankItem = id => ({ id: String(id), name: '', amount: '', who: [] });

export function nextItem(state) {
  if (state.items.length && isBlankItem(state.items.at(-1))) return state;
  return { ...state, items: [...state.items, blankItem(state.nextId)], nextId: state.nextId + 1 };
}

export function removeItem(state, itemId) {
  const item = state.items.find(candidate => candidate.id === itemId);
  if (!item || isBlankItem(item)) return state;
  let items = state.items.filter(candidate => candidate.id !== itemId);
  let nextId = state.nextId;
  if (!items.length || !isBlankItem(items.at(-1))) {
    items = [...items, blankItem(nextId)];
    nextId += 1;
  }
  return { ...state, items, nextId };
}

export function setService(state, value) {
  if (!['none', '10', 'custom'].includes(value) || state.service === value) return state;
  return { ...state, service: value };
}

export function setCustom(state, raw) {
  if (typeof raw !== 'string' || !/^\d{0,3}(?:\.\d?)?$/.test(raw) || Number(raw || 0) > 100 || state.custom === raw) return state;
  return { ...state, custom: raw };
}

const normalizeInteger = (raw, limit) => {
  if (typeof raw !== 'string') return null;
  const digits = raw.replaceAll(',', '');
  if (!/^\d*$/.test(digits)) return null;
  const normalized = digits.replace(/^0+(?=\d)/, '');
  return normalized.length <= limit ? normalized : null;
};

export function setDiscount(state, raw) {
  const discount = normalizeInteger(raw, 7);
  if (discount === null || state.discount === discount) return state;
  return { ...state, discount };
}

export function setPayer(state, memberId) {
  if (memberId !== null && !state.members.some(member => member.id === memberId)) return state;
  if (state.payer === memberId) return state;
  return { ...state, payer: memberId };
}

export function setMulti(state, multi, total) {
  if (typeof multi !== 'boolean' || state.multi === multi) return state;
  let paid = state.paid;
  if (multi) {
    if (state.payer !== null && total > 0 && !Object.values(paid).some(value => value !== '')) {
      paid = { [state.payer]: String(total) };
    }
  } else {
    const entries = Object.entries(paid).filter(([, value]) => value !== '');
    if (entries.length === 1 && entries[0][0] === state.payer && entries[0][1] === String(total)) paid = {};
  }
  return { ...state, multi, paid };
}

export function setPaid(state, memberId, raw) {
  if (!state.members.some(member => member.id === memberId)) return state;
  const amount = normalizeInteger(raw, 10);
  if (amount === null || state.paid[memberId] === amount) return state;
  return { ...state, paid: { ...state.paid, [memberId]: amount } };
}
