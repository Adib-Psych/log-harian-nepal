// Presentation only: derive a table from an existing invoice note without changing stored data.
const MONEY = '€\\d{1,3}(?:\\.\\d{3})*,\\d{2}';
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));

export function parseInvoiceDetail(note) {
  if (typeof note !== 'string') return null;
  const heading = note.match(/^Rincian biaya kumulatif ([^:]+): /);
  if (!heading) return null;
  const totalAt = note.indexOf('. Total kumulatif ', heading[0].length);
  if (totalAt < 0) return null;
  const numbered = note.slice(heading[0].length, totalAt);
  const parts = [...numbered.matchAll(/\((\d+)\) ([\s\S]*?)(?=; \(\d+\) |$)/g)];
  if (!parts.length || parts.map(p => p[0]).join('; ') !== numbered) return null;
  const items = [];
  for (const [index, part] of parts.entries()) {
    if (Number(part[1]) !== index + 1) return null;
    const text = part[2];
    let item, quantity, value, detail = '';
    const calculated = text.match(new RegExp(`^(.+?) = (${MONEY})$`));
    const ticket = text.match(new RegExp(`^(.+?): ([^,]+), (${MONEY})$`));
    const simple = text.match(new RegExp(`^(.+?) (${MONEY})$`));
    if (calculated) {
      let left = calculated[1];
      const qualifier = left.match(/ \(([^()]*)\)$/);
      if (qualifier) { detail = qualifier[1]; left = left.slice(0, qualifier.index); }
      const units = left.match(new RegExp(`^(.+?) (\\d+ (?:hari|malam)(?: × ${MONEY})?)$`));
      if (!units) return null;
      [, item, quantity] = units;
      value = calculated[2];
    } else if (ticket) {
      [, item, quantity, value] = ticket;
    } else if (simple) {
      [, item, value] = simple;
      quantity = '—';
    } else return null;
    items.push({item, quantity, value, note:detail});
  }
  const summary = note.slice(totalAt + 2).match(new RegExp(`^Total kumulatif (${MONEY}) − advance (\\S+) (${MONEY}) = tagihan (\\S+) (${MONEY})\\. Sumber: ([\\s\\S]+)$`));
  if (!summary) return null;
  return {period:heading[1], items, totals:[
    {label:'Total biaya kumulatif', value:summary[1]},
    {label:`Dikurangi advance ${summary[2]}`, value:`−${summary[3]}`},
    {label:`Tagihan ${summary[4]}`, value:summary[5]}
  ], source:summary[6]};
}

// RVO obligations (fee and other-costs lump sum) come first; reimbursements follow (Adib, 6 Dec 2026).
const OBLIGATION_ORDER = [/^Fee pekerjaan\b/i, /^Other costs Kathmandu\b/i, /^Fee\b/i, /^Other costs\b/i];
const rank = item => { const i = OBLIGATION_ORDER.findIndex(re => re.test(item)); return i < 0 ? OBLIGATION_ORDER.length : i; };
const euro = value => { const m = String(value).match(/€(\d{1,3}(?:\.\d{3})*),(\d{2})/); return m ? Number(m[1].replace(/\./g, '')) * 100 + Number(m[2]) : null; };
const formatEuro = cents => '€' + String(Math.floor(cents / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + String(cents % 100).padStart(2, '0');

export function groupInvoiceItems(items) {
  const sorted = items.map((row, i) => ({row, i, r: rank(row.item)})).sort((a, b) => a.r - b.r || a.i - b.i).map(x => x.row);
  const obligations = sorted.filter(row => rank(row.item) < OBLIGATION_ORDER.length);
  const reimbursements = sorted.filter(row => rank(row.item) >= OBLIGATION_ORDER.length);
  const sum = rows => rows.reduce((t, row) => (t === null || euro(row.value) === null) ? null : t + euro(row.value), 0);
  return [
    {key:'wajib', label:'Kewajiban RVO · fee & other costs', rows:obligations, subtotal:sum(obligations)},
    {key:'reimburse', label:'Reimbursement', rows:reimbursements, subtotal:sum(reimbursements)}
  ].filter(g => g.rows.length);
}

export function invoiceDetailHTML(note) {
  const detail = parseInvoiceDetail(note);
  if (!detail) return '';
  const e = escapeHTML;
  const groups = groupInvoiceItems(detail.items);
  const total = euro(detail.totals[0].value);
  const subtotalsOK = groups.every(g => g.subtotal !== null) && groups.reduce((t, g) => t + g.subtotal, 0) === total;
  let n = 0;
  const body = groups.map(g => `<tr class="inv-group inv-group-${g.key}"><th scope="rowgroup" colspan="3">${e(g.label)}</th><td>${subtotalsOK ? e(formatEuro(g.subtotal)) : ''}</td></tr>` +
    g.rows.map(row => `<tr class="inv-row-${g.key}"><td class="inv-no">${++n}</td><th scope="row">${e(row.item)}${row.note?`<small>${e(row.note)}</small>`:''}</th><td>${e(row.quantity)}</td><td>${e(row.value)}</td></tr>`).join('')).join('');
  return `<div class="inv-detail"><p class="inv-table-hint">Geser tabel ke samping untuk melihat semua kolom.</p><div class="inv-table-scroll" tabindex="0" role="region" aria-label="Rincian item invoice"><table class="inv-items"><caption>Rincian biaya kumulatif · ${e(detail.period)}</caption><thead><tr><th scope="col">No</th><th scope="col">Item</th><th scope="col">Jumlah</th><th scope="col">Nilai</th></tr></thead><tbody>${body}</tbody><tfoot>${detail.totals.map(row => `<tr><th scope="row" colspan="3">${e(row.label)}</th><td>${e(row.value)}</td></tr>`).join('')}</tfoot></table></div><p class="inv-source">Sumber: ${e(detail.source)}</p></div>`;
}
