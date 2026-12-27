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

const cleanName = raw => [...String(raw).toWellFormed().trim()].slice(0, 20).join('').trim();

export function nameError(state, raw) {
  const name = cleanName(raw);
  return state.members.some(member => member.name === name)
    ? `已經有${name}了，換個名字才分得出來。`
    : null;
}

export function addMember(state, raw) {
  const name = cleanName(raw);
  if (!name || nameError(state, name)) return state;
  const member = { id: String(state.nextId), name };
  const reminderItemIds = state.items
    .filter(item => item.who.length >= 2 && state.members.every(existing =>
      item.who.includes(existing.id) || state.reminders.some(reminder =>
        reminder.memberId === existing.id && reminder.itemIds.includes(item.id))))
    .map(item => item.id);
  const reminders = reminderItemIds.length
    ? [...state.reminders, { memberId: member.id, itemIds: reminderItemIds }]
    : state.reminders;
  return { ...state, members: [...state.members, member], nextId: state.nextId + 1, reminders };
}

function withoutReminderItems(reminders, itemId) {
  return reminders
    .map(reminder => ({ ...reminder, itemIds: reminder.itemIds.filter(id => id !== itemId) }))
    .filter(reminder => reminder.itemIds.length > 0);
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
  const reminders = state.reminders.filter(reminder => reminder.memberId !== id);
  return { ...state, members, items, paid, payer, multi, reminders };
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
  return { ...state, items, reminders: withoutReminderItems(state.reminders, itemId) };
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
  return { ...state, items, reminders: withoutReminderItems(state.reminders, itemId) };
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
  return { ...state, items, nextId, reminders: withoutReminderItems(state.reminders, itemId) };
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

export function acceptReminder(state, memberId) {
  const reminder = state.reminders.find(candidate => candidate.memberId === memberId);
  if (!reminder) return state;
  const itemIds = new Set(reminder.itemIds);
  const items = state.items.map(item => itemIds.has(item.id) && !item.who.includes(memberId)
    ? { ...item, who: [...item.who, memberId] }
    : item);
  return { ...state, items, reminders: state.reminders.filter(candidate => candidate.memberId !== memberId) };
}

export function dismissReminder(state, memberId) {
  if (!state.reminders.some(reminder => reminder.memberId === memberId)) return state;
  return { ...state, reminders: state.reminders.filter(reminder => reminder.memberId !== memberId) };
}

export function parseState(text) {
  try {
    if (typeof text !== 'string') return null;
    const state = JSON.parse(text);
    if (!state || typeof state !== 'object' || Array.isArray(state)) return null;
    const keys = ['date', 'members', 'items', 'service', 'custom', 'discount', 'multi', 'payer', 'paid', 'reminders', 'nextId'];
    if (Object.keys(state).length !== keys.length || keys.some(key => !Object.hasOwn(state, key))) return null;
    if (!(state.date === null || (typeof state.date === 'string' && /^\d{1,2}\/\d{1,2}$/.test(state.date)))) return null;
    if (!Array.isArray(state.members) || !Array.isArray(state.items) || !Array.isArray(state.reminders)) return null;
    if (!['none', '10', 'custom'].includes(state.service) || typeof state.multi !== 'boolean') return null;
    if (typeof state.custom !== 'string' || !/^\d{0,3}(?:\.\d?)?$/.test(state.custom) || Number(state.custom || 0) > 100) return null;
    if (typeof state.discount !== 'string' || !/^(?:0|[1-9]\d{0,6})?$/.test(state.discount)) return null;
    if (state.payer !== null && typeof state.payer !== 'string') return null;
    if (!Number.isSafeInteger(state.nextId) || state.nextId < 1) return null;
    const memberIds = new Set();
    const memberNames = new Set();
    let maxId = 0;
    for (const member of state.members) {
      if (!member || typeof member !== 'object' || Array.isArray(member) || typeof member.id !== 'string' || !/^\d+$/.test(member.id) ||
          typeof member.name !== 'string' || !member.name.trim() || member.name !== member.name.trim() || [...member.name].length > 20) return null;
      if (memberIds.has(member.id) || memberNames.has(member.name)) return null;
      memberIds.add(member.id); memberNames.add(member.name); maxId = Math.max(maxId, Number(member.id));
    }
    const itemIds = new Set();
    for (const item of state.items) {
      if (!item || typeof item !== 'object' || Array.isArray(item) || typeof item.id !== 'string' || !/^\d+$/.test(item.id) ||
          typeof item.name !== 'string' || typeof item.amount !== 'string' || !/^(?:|[1-9]\d{0,6})$/.test(item.amount) || !Array.isArray(item.who)) return null;
      if (itemIds.has(item.id)) return null;
      itemIds.add(item.id); maxId = Math.max(maxId, Number(item.id));
      const selected = new Set();
      for (const id of item.who) {
        if (typeof id !== 'string' || !memberIds.has(id) || selected.has(id)) return null;
        selected.add(id);
      }
    }
    if (!state.items.length || state.nextId <= maxId) return null;
    if (state.payer !== null && !memberIds.has(state.payer)) return null;
    if (state.multi && state.members.length < 2) return null;
    if (!state.paid || typeof state.paid !== 'object' || Array.isArray(state.paid)) return null;
    for (const [id, amount] of Object.entries(state.paid)) {
      if (!memberIds.has(id) || typeof amount !== 'string' || !/^(?:|0|[1-9]\d{0,9})$/.test(amount)) return null;
    }
    const reminderMembers = new Set();
    for (const reminder of state.reminders) {
      if (!reminder || typeof reminder !== 'object' || Array.isArray(reminder) || typeof reminder.memberId !== 'string' ||
          !memberIds.has(reminder.memberId) || reminderMembers.has(reminder.memberId) || !Array.isArray(reminder.itemIds) || !reminder.itemIds.length) return null;
      reminderMembers.add(reminder.memberId);
      const remindedItems = new Set();
      for (const id of reminder.itemIds) {
        if (typeof id !== 'string' || !itemIds.has(id) || remindedItems.has(id)) return null;
        remindedItems.add(id);
      }
    }
    return state;
  } catch {
    return null;
  }
}
