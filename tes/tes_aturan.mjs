// node tes/tes_aturan.mjs — menghitung keluaran acuan dari js/aturan.js
import * as A from "../js/aturan.js";
import { readFileSync, writeFileSync } from "node:fs";
const v = JSON.parse(readFileSync(new URL("./vektor.json", import.meta.url)));
const out = {
  ringkas: A.ringkas({ cfg: v.cfg, kurs: v.kurs, hari: new Map(Object.entries(v.hari)), entri: new Map(Object.entries(v.entri)) }),
  kanonik: v.kanonik_kasus.map(A.kanonik),
  sisa: A.proyeksiSisa({ hari: new Map(Object.entries(v.hari)) }, v.kontrak, v.cfg),
  rate: ["2026-09-01", "2026-09-15", "2026-10-02", "2026-10-04", "2027-01-01"].map(d => A.rateFor(v.kurs, v.cfg, d)).map(r => [r.npr, r.idr, r.usd]),
};
out.posisi = A.posisiPembayaran(v.pembayaran, v.kontrak, out.sisa);
// kunci yang dikenal: angka harus cocok dengan perhitungan tangan
const r = out.ringkas;
const cek = (n, a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) { console.error("GAGAL", n, a, b); process.exit(1); } };
cek("hari", r.jumlahHari, 4); cek("entri", r.jumlahEntri, 5); cek("billable", r.billable, 3);
cek("tanpaKurs SGD", r.tanpaKurs, ["e4"]);
cek("jatah", r.jatahEUR, 83 * 5 + 38); // ktm: 09-12 (tiba), 09-14, 09-30, 10-02, 10-05 · nepal: 09-20 · luar: 09-10
cek("sisa tercatat (2 Okt libur)", out.sisa.feeTercatat, 0); cek("hari tanpa catatan", out.sisa.hariTanpaCatatan, 9);
cek("fee perkiraan (Minggu libur, hari akhir dihitung)", out.sisa.feePerkiraan, 8);
cek("pembayaran kontrak lain tidak ikut (diajukan hanya 100)", out.posisi.diajukan, 100);
out.k2 = A.proyeksiKontrak2({ hari: new Map() }, v.kontrak2, v.cfg_k2, [19563.5, 19563.5 - 10900.09]);
out.skenario = A.skenarioPelunasan(10900.09, 19563.5, out.k2.totalEUR);
cek("k2 hari fee (2 WFH + 2 travel + 45 + 22)", out.k2.feeHari, 71); cek("k2 malam Nepal", out.k2.ocMalam, 80);
cek("k2 total", out.k2.totalEUR, 31075.27);
cek("total sama di dua skenario", out.skenario.A.masihDiterima, out.skenario.B.masihDiterima);
writeFileSync(new URL("./keluaran_js.json", import.meta.url), JSON.stringify(out, null, 1));
console.log("OK js", JSON.stringify(out.ringkas));
