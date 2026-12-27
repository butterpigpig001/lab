import { calculate, filledItems, formatMoney, isBlankItem, itemLabel, lineShareUrl, messageText } from './split.js';
import {
  acceptReminder, addMember, createState, dismissReminder, nameError, nextItem, parseState, removeItem, removeMember,
  setItemName, stampDate, pressKey, toggleAll, toggleWho, setCustom, setDiscount, setMulti, setPaid, setPayer, setService,
} from './state.js';

let state;
let tab;
let currentId;
let undo = null;
let toastTimer = null;
let undoTimer = null;
let storage = null;
let renderedCurrent = null;
try {
  storage = window.localStorage;
  state = parseState(storage.getItem('dinner-split')) || createState();
} catch {
  state = createState();
}
tab = state.members.length < 2 ? 'members' : 'items';
if (state.items.length && state.items.at(-1).amount !== '' && state.items.at(-1).who.length) state = nextItem(state);
currentId = state.items.at(-1)?.id ?? null;

const $ = selector => document.querySelector(selector);
const localDate = () => {
  const now = new Date();
  return `${now.getMonth() + 1}/${now.getDate()}`;
};

function persist() {
  try { storage?.setItem('dinner-split', JSON.stringify(state)); } catch { /* Storage is optional. */ }
}

function clearToast() {
  clearTimeout(toastTimer);
  clearTimeout(undoTimer);
  undo = null;
  $('#toast').replaceChildren();
}

function showToast(text, undoState = null) {
  clearToast();
  const toast = $('#toast');
  toast.append(document.createTextNode(text));
  if (undoState) {
    undo = undoState;
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = '復原';
    button.addEventListener('click', () => {
      if (!undo) return;
      const previous = undo;
      const activeId = currentId;
      clearToast();
      state = previous.state;
      currentId = state.items.some(item => item.id === activeId)
        ? activeId : previous.currentId;
      persist();
      render();
    });
    toast.append(' ', button);
    undoTimer = setTimeout(clearToast, 8000);
  } else {
    toastTimer = setTimeout(clearToast, 2500);
  }
}

function selectNext() {
  const next = nextItem(state);
  if (next !== state) {
    state = next;
    persist();
  }
  currentId = state.items.at(-1).id;
  render();
}

function commit(next, undoText = null, previousCurrentId = currentId) {
  if (next === state) return false;
  const previous = { state, currentId: previousCurrentId };
  clearToast();
  state = stampDate(next, localDate());
  persist();
  render();
  if (undoText) showToast(undoText, previous);
  return true;
}

function render() {
  const activeElement = document.activeElement;
  const focused = activeElement?.id;
  const focusKey = activeElement?.dataset.focusKey;
  $('#title').textContent = `${state.date || localDate()} 聚餐`;
  document.querySelectorAll('nav button[data-tab]').forEach(button => {
    if (button.dataset.tab === tab) button.setAttribute('aria-current', 'step');
    else button.removeAttribute('aria-current');
  });
  for (const name of ['members', 'items', 'payment', 'result']) {
    $(`#page-${name}`).hidden = name !== tab;
  }
  $('.app').classList.toggle('items-active', tab === 'items');

  const itemList = $('#items');
  itemList.replaceChildren();
  const visibleItems = filledItems(state);
  if (!visibleItems.length) {
    const note = document.createElement('p');
    note.className = 'empty-note';
    note.textContent = '照著帳單，一道一道按。';
    itemList.append(note);
  } else {
    visibleItems.forEach(item => {
      const row = document.createElement('button');
      row.type = 'button';
      row.className = 'item-row';
      row.dataset.itemId = item.id;
      row.dataset.focusKey = `item:${item.id}`;
      row.setAttribute('aria-current', String(item.id === currentId));
      const label = document.createElement('span');
      label.textContent = itemLabel(state, item);
      const who = document.createElement('small');
      const all = state.members.length > 1 && item.who.length === state.members.length;
      who.textContent = all ? '全部的人' : item.who.length
        ? item.who.map(id => state.members.find(member => member.id === id)?.name).filter(Boolean).join('、')
        : '還沒選誰吃';
      if (!item.who.length) who.className = 'empty';
      const amount = document.createElement('strong');
      amount.textContent = item.amount ? formatMoney(Number(item.amount)) : '';
      row.append(label, who, amount);
      row.addEventListener('click', () => { currentId = item.id; render(); });
      itemList.append(row);
    });
  }
  if (tab === 'items' && (renderedCurrent !== currentId || renderedCurrent === null)) {
    const selectedRow = [...itemList.querySelectorAll('.item-row')].find(row => row.dataset.itemId === currentId);
    if (selectedRow) selectedRow.scrollIntoView({ block: 'nearest' });
    else itemList.scrollTop = itemList.scrollHeight;
  }
  renderedCurrent = currentId;
  const currentItem = state.items.find(item => item.id === currentId) || state.items.at(-1);
  const dishName = $('#dish-name');
  if (dishName.value !== currentItem.name) dishName.value = currentItem.name;
  const amountText = currentItem.amount ? formatMoney(Number(currentItem.amount)) : '0';
  $('#amount').textContent = amountText;
  $('#amount').classList.toggle('zero', !currentItem.amount);
  const whoGroup = $('#who');
  whoGroup.replaceChildren();
  if (!state.members.length) {
    const note = document.createElement('p');
    note.className = 'no-members';
    note.textContent = '先到「誰有來」加入名字';
    whoGroup.append(note);
  } else {
    for (const member of state.members) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = member.name;
      button.setAttribute('aria-pressed', String(currentItem.who.includes(member.id)));
      button.dataset.focusKey = `who:${member.id}`;
      button.addEventListener('click', () => commit(toggleWho(state, currentId, member.id)));
      whoGroup.append(button);
    }
  }
  const why = !currentItem.amount ? '先按金額' : !currentItem.who.length ? '再選誰吃的' : '';
  const save = $('#save');
  save.textContent = why || '記好，下一道';
  save.setAttribute('aria-disabled', String(Boolean(why)));
  $('#all').disabled = !state.members.length;

  const list = $('#members');
  list.replaceChildren();
  for (const member of state.members) {
    const li = document.createElement('li');
    const name = document.createElement('span');
    name.className = 'name';
    name.textContent = member.name;
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'remove';
    remove.setAttribute('aria-label', `移除${member.name}`);
    remove.textContent = '移除';
    remove.addEventListener('click', () => commit(removeMember(state, member.id), `已刪除${member.name}`));
    li.append(name, remove);
    list.append(li);
  }

  const reminders = $('#reminders');
  reminders.replaceChildren();
  for (const reminder of state.reminders) {
    const member = state.members.find(candidate => candidate.id === reminder.memberId);
    if (!member) continue;
    const row = document.createElement('div');
    row.className = 'reminder';
    const message = document.createElement('p');
    message.textContent = `${member.name}還沒算進之前全部平分的 ${reminder.itemIds.length} 道`;
    const accept = document.createElement('button');
    accept.type = 'button';
    accept.textContent = '一起算';
    accept.addEventListener('click', () => {
      const next = acceptReminder(state, member.id);
      commit(next, `已把${member.name}算進 ${reminder.itemIds.length} 道`);
    });
    const dismiss = document.createElement('button');
    dismiss.type = 'button';
    dismiss.textContent = '不用';
    dismiss.addEventListener('click', () => commit(dismissReminder(state, member.id)));
    row.append(message, accept, dismiss);
    reminders.append(row);
  }

  const payer = $('#payer');
  payer.replaceChildren();
  payer.hidden = state.multi;
  if (!state.members.length) { payer.hidden = false; payer.textContent = '先加入名字'; }
  for (const member of state.members) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = member.name;
    button.setAttribute('aria-pressed', String(!state.multi && state.payer === member.id));
    button.dataset.focusKey = `payer:${member.id}`;
    button.addEventListener('click', () => commit(setPayer(state, member.id)));
    payer.append(button);
  }
  const multiButton = $('#multi');
  multiButton.hidden = state.members.length < 2;
  multiButton.textContent = state.multi ? '改成一人付' : '不只一人付';
  const paidFields = $('#paid-fields');
  if (!state.multi) { paidFields.replaceChildren(); paidFields.dataset.signature = ''; }
  else {
    const signature = state.members.map(member => member.id).join(',');
    if (paidFields.dataset.signature !== signature) {
      paidFields.replaceChildren();
      paidFields.dataset.signature = signature;
      for (const member of state.members) {
        const label = document.createElement('label');
        const name = document.createElement('span');
        name.className = 'field-name';
        name.textContent = member.name;
        label.append(name);
        const input = document.createElement('input');
        input.id = `paid-${member.id}`;
        input.dataset.memberId = member.id;
        input.inputMode = 'numeric';
        input.placeholder = '0';
        input.autocomplete = 'off';
        const inputUnit = document.createElement('span');
        inputUnit.className = 'input-unit';
        inputUnit.append(input);
        const unitLabel = document.createElement('span');
        unitLabel.textContent = '元';
        inputUnit.append(unitLabel);
        label.append(inputUnit);
        paidFields.append(label);
      }
    }
    for (const member of state.members) {
      const input = $(`#paid-${CSS.escape(member.id)}`);
      const value = state.paid[member.id] || '';
      if (document.activeElement !== input && !input.hasAttribute('aria-invalid') && input.value !== value) input.value = value;
    }
  }
  document.querySelectorAll('#service [data-service]').forEach(button => {
    button.setAttribute('aria-pressed', String(state.service === button.dataset.service));
  });
  $('#custom-row').hidden = state.service !== 'custom';
  const customInput = $('#custom');
  const customValue = state.custom;
  if (document.activeElement !== customInput && !customInput.hasAttribute('aria-invalid') && customInput.value !== customValue) customInput.value = customValue;
  const discountInput = $('#discount');
  const discountValue = state.discount;
  if (document.activeElement !== discountInput && !discountInput.hasAttribute('aria-invalid') && discountInput.value !== discountValue) discountInput.value = discountValue;

  const result = calculate(state);
  $('#total').textContent = formatMoney(result.total);
  $('#check-bill').hidden = result.total <= 0;
  const pending = $('#pending');
  const transfers = $('#transfers');
  const shares = $('#shares');
  const copy = $('#copy');
  pending.textContent = tab === 'result' && result.missing
    ? `${result.missing.text}，補齊後就會算出來。` : '';
  transfers.replaceChildren();
  shares.replaceChildren();
  copy.hidden = Boolean(result.missing);
  if (!result.missing) {
    if (result.transfers.length === 0) {
      const none = document.createElement('p');
      none.textContent = '不用互相轉帳';
      transfers.append(none);
    } else {
      for (const transfer of result.transfers) {
        const row = document.createElement('div');
        row.className = 'transfer-row';
        const people = document.createElement('span');
        people.textContent = `${transfer.from}給${transfer.to}`;
        const amount = document.createElement('strong');
        amount.textContent = formatMoney(transfer.amount);
        row.append(people, amount);
        transfers.append(row);
      }
    }
    for (const row of result.rows) {
      const entry = document.createElement('div');
      entry.className = 'share-row';
      const name = document.createElement('span');
      name.textContent = `${row.name}${row.ate ? '' : '（沒有餐點）'}`;
      const amount = document.createElement('strong');
      amount.textContent = formatMoney(row.share);
      entry.append(name, amount);
      shares.append(entry);
    }
  }
  const main = $('#main');
  main.classList.toggle('missing', Boolean(result.missing));
  main.textContent = result.missing?.text ?? (tab === 'result' ? '分享到 LINE' : '看結果');
  $('#name-error').hidden = !$('#name-error').textContent;
  if (focusKey) {
    const escaped = CSS.escape(focusKey);
    document.querySelector(`[data-focus-key="${escaped}"]`)?.focus({ preventScroll: true });
  } else if (focused && document.getElementById(focused)) document.getElementById(focused).focus({ preventScroll: true });
}

$('#member-form').addEventListener('submit', event => {
  event.preventDefault();
  const input = $('#new-name');
  const raw = input.value;
  const next = addMember(state, raw);
  if (next === state) {
    const error = nameError(state, raw);
    if (error) {
      $('#name-error').textContent = error;
      $('#name-error').hidden = false;
    }
    return;
  }
  $('#name-error').textContent = '';
  input.value = '';
  commit(next);
  input.focus({ preventScroll: true });
});

$('#new-name').addEventListener('input', () => {
  $('#name-error').textContent = '';
  $('#name-error').hidden = true;
});

document.querySelectorAll('nav button[data-tab]').forEach(button => {
  button.addEventListener('click', () => { tab = button.dataset.tab; render(); });
});

$('#main').addEventListener('click', () => {
  const result = calculate(state);
  const missing = result.missing;
  if (!missing) {
    if (tab === 'result') {
      window.open(lineShareUrl(messageText(state, result)), '_blank', 'noopener');
    } else {
      tab = 'result';
      render();
    }
    return;
  }
  if (missing.itemId) currentId = missing.itemId;
  tab = missing.kind === 'members' ? 'members'
    : ['items', 'amount', 'who'].includes(missing.kind) ? 'items' : 'payment';
  render();
  if (missing.kind === 'discount') $('#discount').scrollIntoView({ block: 'nearest' });
});

$('#copy').addEventListener('click', async () => {
  const result = calculate(state);
  if (result.missing) return;
  try {
    await navigator.clipboard.writeText(messageText(state, result));
    showToast('已複製');
  } catch {
    showToast('這個瀏覽器不能複製，請改用分享到 LINE');
  }
});

$('#multi').addEventListener('click', () => {
  commit(setMulti(state, !state.multi, calculate(state).total));
});

$('#service').addEventListener('click', event => {
  const button = event.target.closest('[data-service]');
  if (button) commit(setService(state, button.dataset.service));
});

$('#custom').addEventListener('input', event => {
  const input = event.currentTarget;
  commit(setCustom(state, input.value));
  if (input.value !== state.custom) input.value = state.custom;
});

$('#discount').addEventListener('input', event => {
  const input = event.currentTarget;
  const value = input.value;
  if (/[^\d,]/.test(value)) {
    input.setAttribute('aria-invalid', 'true');
    return;
  }
  input.removeAttribute('aria-invalid');
  commit(setDiscount(state, input.value));
  if (input.value !== state.discount) input.value = state.discount;
});

$('#discount').addEventListener('blur', event => {
  event.currentTarget.removeAttribute('aria-invalid');
  event.currentTarget.value = state.discount;
});

$('#paid-fields').addEventListener('input', event => {
  const input = event.target.closest('input[data-member-id]');
  if (!input) return;
  const value = input.value;
  if (/[^\d,]/.test(value)) {
    input.setAttribute('aria-invalid', 'true');
    return;
  }
  input.removeAttribute('aria-invalid');
  commit(setPaid(state, input.dataset.memberId, input.value));
  const paid = state.paid[input.dataset.memberId] || '';
  if (input.value !== paid) input.value = paid;
});

$('#paid-fields').addEventListener('blur', event => {
  const input = event.target.closest('input[data-member-id]');
  if (!input) return;
  input.removeAttribute('aria-invalid');
  input.value = state.paid[input.dataset.memberId] || '';
}, true);

$('#dish-name').addEventListener('input', event => {
  const next = setItemName(state, currentId, event.currentTarget.value);
  if (next !== state) commit(next);
});

$('#pad').addEventListener('click', event => {
  const key = event.target.closest('[data-key]')?.dataset.key;
  if (key) commit(pressKey(state, currentId, key));
});
$('#all').addEventListener('click', () => commit(toggleAll(state, currentId)));
$('#delete-item').addEventListener('click', () => {
  const selected = state.items.find(item => item.id === currentId);
  if (!selected || isBlankItem(selected)) return;
  const previousCurrentId = currentId;
  const message = selected.name.trim() || ' 1 道餐點';
  const next = removeItem(state, currentId);
  currentId = next.items.at(-1).id;
  commit(next, `已刪除${message}`, previousCurrentId);
});
$('#save').addEventListener('click', () => {
  const item = state.items.find(candidate => candidate.id === currentId);
  if (item?.amount && item.who.length) selectNext();
});

document.addEventListener('keydown', event => {
  if (tab !== 'items' || $('#confirm').open || event.target.matches('input') ||
      event.ctrlKey || event.metaKey || event.altKey) return;
  const key = /^\d$/.test(event.key) ? event.key : event.key === 'Backspace' ? 'back' : null;
  if (!key) return;
  event.preventDefault();
  commit(pressKey(state, currentId, key));
});

$('#clear').addEventListener('click', () => {
  $('#confirm-text').textContent = `清除 ${state.date || localDate()} 聚餐的所有內容？`;
  $('#confirm').showModal();
});
$('#cancel-clear').addEventListener('click', () => $('#confirm').close());
$('#confirm-clear').addEventListener('click', () => {
  $('#confirm').close();
  clearToast();
  state = createState();
  currentId = state.items[0].id;
  tab = 'members';
  try { storage?.removeItem('dinner-split'); } catch { /* Storage is optional. */ }
  $('#new-name').value = '';
  $('#name-error').textContent = '';
  render();
});

render();
