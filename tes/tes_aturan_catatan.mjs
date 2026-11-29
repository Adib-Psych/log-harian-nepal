// Uji aturan Firestore koleksi catatan — jalankan dengan emulator Firestore di 127.0.0.1:8085:
//   java -jar cloud-firestore-emulator-*.jar --host 127.0.0.1 --port 8085 &
//   npm i @firebase/rules-unit-testing@3 firebase@10 && node tes/tes_aturan_catatan.mjs firestore.rules
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";
import { doc, setDoc, updateDoc, deleteDoc, getDoc, serverTimestamp } from "firebase/firestore";
import fs from "node:fs";
const env = await initializeTestEnvironment({ projectId: "log-harian-nepal", firestore: { rules: fs.readFileSync(process.argv[2], "utf8"), host: "127.0.0.1", port: 8085 } });
const EMAIL = "asroriadib@gmail.com";
await env.withSecurityRulesDisabled(async c => {
  const d = c.firestore();
  await setDoc(doc(d, "akses/u1"), { nama: "Adib" });
  await setDoc(doc(d, "catatan/post"), { tanggal: "2026-11-25", arah: "keluar", jumlah: 1, mataUang: "IDR", rekening: "BCA", uraian: "x", status: "terposting" });
  await setDoc(doc(d, "catatan/draf1"), { tanggal: "2026-11-25", arah: "keluar", jumlah: 1, mataUang: "IDR", rekening: "BCA", uraian: "x", status: "draf" });
  await setDoc(doc(d, "catatan/draf2"), { tanggal: "2026-11-25", arah: "keluar", jumlah: 1, mataUang: "IDR", rekening: "BCA", uraian: "x", status: "draf" });
});
const adib = env.authenticatedContext("u1", { email: EMAIL }).firestore();
const asing = env.authenticatedContext("u9", { email: "x@y.com" }).firestore();
const anon = env.unauthenticatedContext().firestore();
const J = o => ({ ...o, _oleh: EMAIL, _waktu: serverTimestamp(), _lewat: "halaman", _alasan: null });
const OK = { tanggal: "2026-11-29", arah: "keluar", jumlah: 75000, mataUang: "IDR", rekening: "BCA", uraian: "Pulsa Christo", catatanAgen: null, status: "draf", createdAt: "x", updatedAt: "x" };
const K = [
  ["buat draf sah", 1, () => setDoc(doc(adib, "catatan/a1"), J(OK))],
  ["buat langsung terposting", 0, () => setDoc(doc(adib, "catatan/a2"), J({ ...OK, status: "terposting" }))],
  ["buat jumlah 0", 0, () => setDoc(doc(adib, "catatan/a3"), J({ ...OK, jumlah: 0 }))],
  ["buat uraian kosong", 0, () => setDoc(doc(adib, "catatan/a4"), J({ ...OK, uraian: "" }))],
  ["buat mata uang asing", 0, () => setDoc(doc(adib, "catatan/a5"), J({ ...OK, mataUang: "JPY" }))],
  ["buat dengan jejak email palsu", 0, () => setDoc(doc(adib, "catatan/a6"), { ...OK, _oleh: "lain@x.com", _waktu: serverTimestamp() })],
  ["akun tanpa akses", 0, () => setDoc(doc(asing, "catatan/a7"), { ...OK, _oleh: "x@y.com", _waktu: serverTimestamp() })],
  ["tanpa login", 0, () => setDoc(doc(anon, "catatan/a8"), OK)],
  ["ubah draf (set)", 1, () => setDoc(doc(adib, "catatan/draf1"), J({ ...OK, jumlah: 80000 }))],
  ["ubah draf jadi terposting dari halaman", 0, () => setDoc(doc(adib, "catatan/draf1"), J({ ...OK, status: "terposting" }))],
  ["ubah catatan terposting", 0, () => setDoc(doc(adib, "catatan/post"), J(OK))],
  ["hapus draf", 1, () => deleteDoc(doc(adib, "catatan/draf2"))],
  ["hapus terposting", 0, () => deleteDoc(doc(adib, "catatan/post"))],
  ["baca catatan", 1, () => getDoc(doc(adib, "catatan/post"))],
  ["entri (tab Harian) tetap bisa ditulis", 1, () => setDoc(doc(adib, "entri/e1"), J({ tanggal: "2026-11-29", jumlah: 1 }))],
  ["koleksi asing ditolak", 0, () => setDoc(doc(adib, "asing/x"), J({ a: 1 }))],
];
let gagal = 0;
for (const [n, harap, f] of K) {
  try { await (harap ? assertSucceeds(f()) : assertFails(f())); console.log("  ✓", n); }
  catch (e) { gagal++; console.log("  ✗", n, String(e.message).slice(0, 160)); }
}
await env.cleanup();
console.log(gagal ? `TIDAK LULUS (${gagal})` : `LULUS ${K.length}/${K.length}`); process.exit(gagal ? 1 : 0);
