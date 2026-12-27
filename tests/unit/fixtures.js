export function makeState({ members = [], items, ...overrides } = {}) {
  const memberIds = new Map(members.map((name, index) => [name, String(index + 1)]));
  const normalizedItems = items === undefined
    ? [{ id: String(members.length + 1), name: '', amount: '', who: [] }]
    : items.map(([amount, whoNames, name], index) => ({
        id: String(members.length + index + 1),
        name: name ?? '',
        amount: amount === '' ? '' : String(amount),
        who: whoNames.map(who => memberIds.get(who)),
      }));

  const { payer, paid, ...rest } = overrides;
  const idPaid = Object.fromEntries(Object.entries(paid ?? {}).map(([name, amount]) => [memberIds.get(name), String(amount)]));
  return {
    date: '12/27',
    members: members.map((name, index) => ({ id: String(index + 1), name })),
    items: normalizedItems,
    service: 'none',
    custom: '',
    discount: '',
    multi: false,
    payer: payer == null ? null : memberIds.get(payer),
    paid: idPaid,
    reminders: [],
    nextId: members.length + normalizedItems.length + 1,
    ...rest,
  };
}
