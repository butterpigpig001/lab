export function isBlankItem(item) {
  return item.name.trim() === '' && item.amount === '' && item.who.length === 0;
}

export function filledItems(state) {
  return state.items.filter(item => !isBlankItem(item));
}

export function itemLabel(state, item) {
  const name = item.name.trim();
  if (name) return name;
  return `第 ${filledItems(state).indexOf(item) + 1} 道`;
}

export function formatMoney(n) {
  return Math.trunc(n).toLocaleString('en-US');
}

export function servicePermille(state) {
  if (state.service === '10') return 100;
  if (state.service !== 'custom' || state.custom === '') return 0;
  const [whole = '0', fraction = ''] = state.custom.split('.');
  return Number(whole) * 10 + Number((fraction + '0').slice(0, 1));
}

const gcd = (a, b) => b === 0n ? a : gcd(b, a % b);
const lcm = (a, b) => a / gcd(a, b) * b;

export function calculate(state) {
  const items = filledItems(state);
  const amounts = items.map(item => item.amount === '' ? null : Number(item.amount));
  const subtotal = amounts.reduce((sum, amount) => sum + (amount ?? 0), 0);
  const permille = servicePermille(state);
  const gross = Math.floor((subtotal * (1000 + permille) + 500) / 1000);
  const discount = state.discount === '' ? 0 : Number(state.discount);
  const total = Math.max(0, gross - discount);
  const result = { total, permille, discount, missing: null, rows: [], transfers: [] };

  if (state.members.length < 2) {
    result.missing = { kind: 'members', text: '至少加入 2 個人' };
    return result;
  }
  if (items.length === 0) {
    result.missing = { kind: 'items', text: '還沒填餐點' };
    return result;
  }
  const amountMissing = items.filter(item => item.amount === '');
  if (amountMissing.length) {
    result.missing = { kind: 'amount', text: `有 ${amountMissing.length} 道沒填金額`, itemId: amountMissing[0].id };
    return result;
  }
  const whoMissing = items.filter(item => item.who.length === 0);
  if (whoMissing.length) {
    result.missing = { kind: 'who', text: `還有 ${whoMissing.length} 道沒選誰吃`, itemId: whoMissing[0].id };
    return result;
  }
  if (discount > gross) {
    result.missing = { kind: 'discount', text: '折扣比總計還多' };
    return result;
  }

  if (state.multi) {
    const paid = state.members.reduce((sum, member) => sum + Number(state.paid[member.id] || 0), 0);
    if (paid !== total) {
      const diff = Math.abs(total - paid);
      result.missing = { kind: 'payer', text: `代墊${paid < total ? '還差' : '多了'} ${formatMoney(diff)} 元` };
      return result;
    }
  } else if (total > 0 && state.payer == null) {
    result.missing = { kind: 'payer', text: '還沒選誰先付' };
    return result;
  }

  const common = items.reduce((value, item) => lcm(value, BigInt(item.who.length)), 1n);
  const weights = state.members.map(member => items.reduce((sum, item) => {
    if (!item.who.includes(member.id)) return sum;
    return sum + BigInt(item.amount) * (common / BigInt(item.who.length));
  }, 0n));
  const denominator = BigInt(subtotal) * common;
  const allocations = weights.map(weight => denominator === 0n
    ? { share: 0, remainder: 0n }
    : { share: Number(BigInt(total) * weight / denominator), remainder: BigInt(total) * weight % denominator });
  let remaining = total - allocations.reduce((sum, allocation) => sum + allocation.share, 0);
  const order = allocations.map((allocation, index) => ({ index, remainder: allocation.remainder }))
    .sort((a, b) => a.remainder === b.remainder ? a.index - b.index : a.remainder > b.remainder ? -1 : 1);
  for (const { index } of order) {
    if (remaining <= 0) break;
    if (weights[index] > 0n) {
      allocations[index].share++;
      remaining--;
    }
  }

  result.rows = state.members.map((member, index) => ({
    id: member.id,
    name: member.name,
    share: allocations[index].share,
    paid: state.multi ? Number(state.paid[member.id] || 0) : state.payer === member.id ? total : 0,
    ate: items.some(item => item.who.includes(member.id)),
  }));

  const net = result.rows.map(row => row.paid - row.share);
  while (true) {
    let debtor = -1;
    let creditor = -1;
    for (let index = 0; index < net.length; index++) {
      if (net[index] < 0 && (debtor === -1 || net[index] < net[debtor])) debtor = index;
      if (net[index] > 0 && (creditor === -1 || net[index] > net[creditor])) creditor = index;
    }
    if (debtor === -1 || creditor === -1) break;
    const amount = Math.min(-net[debtor], net[creditor]);
    result.transfers.push({
      from: result.rows[debtor].name,
      to: result.rows[creditor].name,
      amount,
    });
    net[debtor] += amount;
    net[creditor] -= amount;
  }
  return result;
}

export function messageText(state, result) {
  const details = [];
  if (result.permille > 0) details.push(`含服務費 ${result.permille / 10}%`);
  if (result.discount > 0) details.push(`已折 ${formatMoney(result.discount)} 元`);
  const firstLine = `🍽 ${state.date} 聚餐，共 ${formatMoney(result.total)} 元${details.length ? `（${details.join('，')}）` : ''}`;
  const lines = [firstLine, result.rows.map(row => `${row.name} ${formatMoney(row.share)}`).join('｜'), ''];

  if (result.total > 0) {
    const payers = result.rows.filter(row => row.paid > 0)
      .map(row => `${row.name}先付 ${formatMoney(row.paid)}`);
    lines.push(payers.join('、'));
  }
  if (result.transfers.length === 0) {
    lines.push('不用互相轉帳');
  } else {
    lines.push(...result.transfers.map(transfer => `→ ${transfer.from}給${transfer.to} ${formatMoney(transfer.amount)}`));
  }
  return lines.join('\n');
}

export function lineShareUrl(text) {
  return `https://line.me/R/share?text=${encodeURIComponent(text)}`;
}
