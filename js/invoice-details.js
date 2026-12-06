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

export function invoiceDetailHTML(note) {
  const detail = parseInvoiceDetail(note);
  if (!detail) return '';
  const e = escapeHTML;
  return `<div class="inv-detail"><p class="inv-table-hint">Geser tabel ke samping untuk melihat semua kolom.</p><div class="inv-table-scroll" tabindex="0" role="region" aria-label="Rincian item invoice"><table class="inv-items"><caption>Rincian biaya kumulatif · ${e(detail.period)}</caption><thead><tr><th scope="col">Item</th><th scope="col">Jumlah</th><th scope="col">Nilai</th></tr></thead><tbody>${detail.items.map(row => `<tr><th scope="row">${e(row.item)}${row.note?`<small>${e(row.note)}</small>`:''}</th><td>${e(row.quantity)}</td><td>${e(row.value)}</td></tr>`).join('')}</tbody><tfoot>${detail.totals.map(row => `<tr><th scope="row" colspan="2">${e(row.label)}</th><td>${e(row.value)}</td></tr>`).join('')}</tfoot></table></div><p class="inv-source">Sumber: ${e(detail.source)}</p></div>`;
}
