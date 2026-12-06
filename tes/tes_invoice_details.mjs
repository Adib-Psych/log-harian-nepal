import assert from 'node:assert/strict';
import { groupInvoiceItems, invoiceDetailHTML, parseInvoiceDetail } from '../js/invoice-details.js';

// Synthetic values only: no owner's financial records belong in this repository.
const note='Rincian biaya kumulatif 1–5 Jan 2026: (1) Fee pekerjaan 2 hari × €100,00 = €200,00; (2) Fee travel 1 hari × €100,00 = €100,00; (3) Tiket PP Kota A–Kota B + bagasi: 1 PP, €50,00; (4) Akomodasi 3 malam (1–4 Jan, termasuk sewa di muka) = €60,00; (5) Other costs Kota A 2 hari × €10,00 = €20,00; (6) Other costs luar Kota A 1 hari × €5,00 = €5,00; (7) Visa €4,00; (8) Transport Kota A–Kota B €1,00. Total kumulatif €440,00 − advance CONTOH-01 €300,00 = tagihan CONTOH-02 €140,00. Sumber: Contoh sintetis; rincian ini bukan tambahan biaya.';
const details=parseInvoiceDetail(note);
assert.equal(details.period,'1–5 Jan 2026');
assert.equal(details.items.length,8);
assert.deepEqual(details.items[0],{item:'Fee pekerjaan',quantity:'2 hari × €100,00',value:'€200,00',note:''});
assert.deepEqual(details.items[2],{item:'Tiket PP Kota A–Kota B + bagasi',quantity:'1 PP',value:'€50,00',note:''});
assert.deepEqual(details.items[3],{item:'Akomodasi',quantity:'3 malam',value:'€60,00',note:'1–4 Jan, termasuk sewa di muka'});
assert.deepEqual(details.items[7],{item:'Transport Kota A–Kota B',quantity:'—',value:'€1,00',note:''});
assert.deepEqual(details.totals,[{label:'Total biaya kumulatif',value:'€440,00'},{label:'Dikurangi advance CONTOH-01',value:'−€300,00'},{label:'Tagihan CONTOH-02',value:'€140,00'}]);
const html=invoiceDetailHTML(note);
assert.match(html,/<table[\s>]/);
assert.match(html,/<caption>Rincian biaya kumulatif · 1–5 Jan 2026<\/caption>/);
assert.equal((html.match(/scope="col"/g)||[]).length,4);
assert.equal((html.match(/scope="row"/g)||[]).length,11);
assert.match(html,/No<\/th><th scope="col">Item<\/th><th scope="col">Jumlah<\/th><th scope="col">Nilai/);
// RVO obligations first (1 fee pekerjaan, 2 other costs Kota A), reimbursements below (Adib 6 Dec 2026)
const groups=groupInvoiceItems(details.items);
assert.deepEqual(groups.map(g=>g.key),['wajib','reimburse']);
assert.deepEqual(groups[0].rows.map(r=>r.item),['Fee pekerjaan','Fee travel','Other costs Kota A','Other costs luar Kota A']);
assert.deepEqual(groups[1].rows.map(r=>r.item),['Tiket PP Kota A–Kota B + bagasi','Akomodasi','Visa','Transport Kota A–Kota B']);
assert.equal(groups[0].subtotal,32500); assert.equal(groups[1].subtotal,11500);
const order=[...html.matchAll(/<td class="inv-no">(\d+)<\/td><th scope="row">([^<]+)/g)].map(m=>m[1]+' '+m[2]);
assert.equal(order[0],'1 Fee pekerjaan');
assert.equal(order[4],'5 Tiket PP Kota A–Kota B + bagasi');
assert.match(html,/Kewajiban RVO · fee &amp; other costs<\/th><td>€325,00/);
assert.match(html,/Reimbursement<\/th><td>€115,00/);
assert.ok(html.indexOf('inv-group-wajib')<html.indexOf('inv-group-reimburse'));
assert.match(html,/rincian ini bukan tambahan biaya/);
assert.ok(!html.includes('(1)'));
for(const value of [null,undefined,'','catatan biasa',note.replace('(4)','(9)'),note.replace('€200,00','tidak diketahui'),note.replace(' = tagihan ',' / tagihan ')]){
  assert.equal(parseInvoiceDetail(value),null);
  assert.equal(invoiceDetailHTML(value),'');
}
const attack=note.replace('Fee pekerjaan','<img src=x onerror=alert(1)>').replace('Contoh sintetis','<script>alert(2)</script>');
const safe=invoiceDetailHTML(attack);
assert.ok(!safe.includes('<img')&&!safe.includes('<script>'));
assert.match(safe,/&lt;img/);
assert.match(safe,/&lt;script&gt;/);
console.log('PASS invoice detail: 8 synthetic items, quantities, exact values, totals, accessibility, fallback and escaping');
// With the Kathmandu wording used on the live page, other costs Kathmandu is row 2.
const ktm=groupInvoiceItems(parseInvoiceDetail(note.replaceAll('Kota A','Kathmandu')).items);
assert.deepEqual(ktm[0].rows.map(r=>r.item),['Fee pekerjaan','Other costs Kathmandu','Fee travel','Other costs luar Kathmandu']);
console.log('PASS invoice grouping: RVO obligations first, reimbursements below, subtotals add up');
