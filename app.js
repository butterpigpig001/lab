import { calculate, formatMoney } from './split.js';
import {
  acceptReminder, addMember, createState, dismissReminder, nameError, nextItem, parseState, removeMember, stampDate,
} from './state.js';

let state;
let tab;
let currentId;
let undo = null;
let toastTimer = null;
let undoTimer = null;
let storage = null;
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

function commit(next, undoText = null) {
  if (next === state) return false;
  const previous = { state, currentId };
  clearToast();
  state = stampDate(next, localDate());
  persist();
  render();
  if (undoText) showToast(undoText, previous);
  return true;
}

function render() {
  const focused = document.activeElement?.id;
  $('#title').textContent = `${state.date || localDate()} 聚餐`;
  document.querySelectorAll('nav button[data-tab]').forEach(button => {
    if (button.dataset.tab === tab) button.setAttribute('aria-current', 'step');
    else button.removeAttribute('aria-current');
  });
  for (const name of ['members', 'items', 'payment', 'result']) {
    $(`#page-${name}`).hidden = name !== tab;
  }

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

  const result = calculate(state);
  $('#total').textContent = formatMoney(result.total);
  $('#check-bill').hidden = result.total <= 0;
  const main = $('#main');
  main.classList.toggle('missing', Boolean(result.missing));
  main.textContent = result.missing?.text ?? '看結果';
  $('#name-error').hidden = !$('#name-error').textContent;
  if (focused && document.getElementById(focused)) document.getElementById(focused).focus({ preventScroll: true });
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
  const missing = calculate(state).missing;
  if (!missing) { tab = 'result'; render(); return; }
  tab = missing.kind === 'members' ? 'members'
    : ['items', 'amount', 'who'].includes(missing.kind) ? 'items' : 'payment';
  render();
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
