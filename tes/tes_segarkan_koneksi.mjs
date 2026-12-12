// Kunci perbaikan 12 Des 2026: tab Safari yang lama di latar menampilkan data basi.
// Halaman wajib membuka ulang sambungan Firestore saat tab kembali terlihat atau jaringan kembali.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const store = readFileSync(new URL("../js/store.js", import.meta.url), "utf8");
const app = readFileSync(new URL("../js/app.js", import.meta.url), "utf8");
assert.match(store, /export async function segarkanKoneksi\(\)\s*\{\s*await disableNetwork\(fs\);\s*await enableNetwork\(fs\);/);
assert.match(app, /segarkanKoneksi \} from "\.\/store\.js"/);
assert.match(app, /addEventListener\("visibilitychange"[\s\S]{0,300}segarkanKoneksi\(\)/);
assert.match(app, /addEventListener\("online"[\s\S]{0,120}segarkanKoneksi\(\)/);
console.log("OK segarkan koneksi");
