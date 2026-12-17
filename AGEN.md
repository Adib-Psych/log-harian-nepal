# Panduan agen — Log Harian Nepal v2

Berlaku untuk **agen mana pun (Claude utama, Hermes cadangan)** — THE BRAIN §5.15.
Halaman: https://adib-psych.github.io/log-harian-nepal/ · Data: Firestore proyek `log-harian-nepal` (asia-south1).

## Satu sumber, satu buku aturan
- Data hanya di Firestore. Repo ini berisi kode saja; **jangan pernah commit data, cadangan, atau kunci**.
- Rumus (kurs per tanggal, jatah other costs, ringkasan) ada di `js/aturan.js` dan padanannya `alat/aturan.py`.
  Keduanya dikunci tes: `node tes/tes_aturan.mjs && python3 tes/tes_aturan.py`. Ubah keduanya bersamaan.
- Kurs: kurs terakhir yang tanggalnya ≤ tanggal transaksi (NRB untuk NPR/USD, BI nilai tengah untuk IDR).
  Mata uang tanpa kurs (mis. SGD) **tidak dianggap nol** — `ringkas` menampilkannya di `tanpaKurs`.

## Jejak perubahan (wajib)
Setiap tulisan menyimpan `_oleh`, `_waktu` (waktu server), `_lewat`, `_alasan`, dan menambah satu dokumen
di koleksi `jejak` (tidak bisa diubah/dihapus). Alasan ditulis konkret: siapa yang minta dan dari bukti apa.

## Jalur tulis
| Agen | Jalur | Cara |
|---|---|---|
| Adib | Halaman | Masuk dengan Google |
| Claude | Halaman lewat Claude in Chrome (akun Google Adib sudah masuk) | `await LH.tulisEntri({...}, "alasan")`, `LH.tulisHari`, `LH.tulisKurs`, `LH.hapusEntri`, `LH.ringkas()`, `await LH.sidik()` |
| Hermes | `alat/logharian.py` di Luna | `python3 alat/logharian.py ringkas` · `tulis entri <id> --json ... --alasan ...` · `kurs <tanggal> ...` · `cadangkan --ke ...` |

Bentuk entri: `{tanggal, kategori, jumlah, mataUang, perlakuan, ket, lampiran:[]}`
— kategori: makan, transport, belanja, komunikasi, akomodasi, tiket, visa, kerja, lain;
perlakuan: oc (jatah other costs), rvo, who, cek (belum pasti), pribadi.

## Tab Pembayaran (25 Nov 2026)
- Data: koleksi `pembayaran/{id}` (nomor, jenis, periode, totalBiayaEUR, jumlahEUR, hariFee, diajukan, status dibayar|diajukan, tanggalBayar, diterimaIDR, catatan) dan `config/kontrak` (plafonEUR, akhir, invoiceSampai, libur, hariFeeAnggaran, akomodasiProyeksiEUR, lainProyeksiEUR, catatan).
- Rumus: `proyeksiSisa` + `posisiPembayaran` di `js/aturan.js` (padanan Python di `alat/aturan.py`).
- Setelah invoice baru diajukan: tambah dokumen `pembayaran` berstatus `diajukan`, lalu perbarui `config/kontrak.invoiceSampai` ke akhir periode invoice itu. Status `dibayar`, tanggal dan nominal Rupiah = ranah Adib (dari mutasi bank atau konfirmasi Adib).

## Tab Catatan — catatan cepat keuangan pribadi (29 Nov 2026)
Keputusan Adib 22 Nov (form catatan cepat untuk keuangan pribadi) dan 29 Nov (form tinggal di Log Harian v2, bukan di dashboard Buku Besar Luna).
- Data: koleksi `catatan/{id}`: `{tanggal, arah: keluar|masuk, jumlah, mataUang: IDR|NPR|USD|EUR|SGD, rekening, uraian, catatanAgen, status: draf|terposting|batal, postingRef, dipostingOleh, dipostingWaktu, createdAt, updatedAt}`.
- Halaman hanya membuat dan mengubah **draf**; draf boleh dihapus. Status `terposting` hanya diisi agen lewat CLI setelah catatan benar-benar ditulis ke Budget Plan (aturan Firestore menolak halaman mengubah status itu; catatan terposting tidak bisa diubah atau dihapus dari halaman).
- Bukan master. Master tetap `Budget Plan ADB 2026.xlsx` (DECISIONS_LOG 22 Nov). Belanja harian Nepal tetap di tab Harian (koleksi `entri`).
- **Alur posting (agen mana pun, Claude utama, Hermes cadangan):**
  1. `python3 alat/logharian.py catatan` → daftar draf.
  2. Untuk tiap draf: cari blok yang benar (rekening → blok BNI/BCA/kartu, bulan → sheet `Mmm'26`), cek duplikat (tanggal + nominal + uraian sudah ada di blok itu?), lalu tulis lewat Excel tersembunyi sesuai DNA di `Financial Report ADB/CLAUDE.md` (kunci `Kunci Budget Plan.txt`, cadangan + receipt di `.budget-history/`, baca ulang, sel cek kartu = 0). Mata uang asing: ikuti format label valas di DECISIONS_LOG 15 Nov. Rekening "Belum tahu" atau "Tunai" yang tidak jelas bloknya → tanya Adib (pilihan ganda), jangan ditebak.
  3. `python3 alat/logharian.py posting <id> --ref "Budget Plan ADB 2026.xlsx Nov'26!H23" --alasan "..."` → status terposting + rujukan sel. Perintah ini menolak catatan yang bukan draf (tidak memposting ulang).
- **Pintu utama = dashboard Buku Besar di Luna** (menu Catat, keputusan Adib 29 Nov): server Luna memanggil `logharian.py catat` / `hapus-draf` dengan `LH_OLEH=adib:buku-besar-luna`. Tab Catatan di halaman ini = pintu cadangan saat Luna mati. Keduanya menulis koleksi yang sama.
- Kolom `kantong` (opsional, 29 Nov): pilihan Adib dari 15 kantong Buku Besar. Saat posting, bila terisi, catat kantong itu di lapisan koreksi Buku Besar (`Kerja Fase 1/koreksi_kantong_fase1.json` lewat generatornya) untuk baris Budget Plan yang baru ditulis; bila kosong, klasifikasi biasa berlaku dan yang ragu ditanyakan.
- Jangan memposting draf yang sudah ada barisnya di Budget Plan; tandai terposting dengan rujukan baris yang sudah ada dan sebut di alasan.
- Aturan Firestore koleksi ini diuji dengan emulator (16 kasus) sebelum dirilis; service account Hermes **tidak** punya izin merilis aturan (firebaserules), jadi perubahan aturan dirilis lewat konsol Firebase oleh Adib atau agen di sesi Adib.

## Sinkron mingguan (Hermes)
Setiap Senin pagi Hermes menjalankan `cadangkan` lalu langkah Excel di `Financial Report ADB/Nepal RVO 2026/Prompt Sinkron Mingguan v2.md` (keputusan Adib 25 Nov 2026).

## Kunci Hermes
Service account dibuat di konsol Firebase (Project settings → Service accounts → Generate new private key).
Simpan di `~/.config/log-harian-nepal/kunci.json` dengan `chmod 600`. Jangan dipindah ke folder Claude, repo, chat, atau Thar Lay.

## Ranah Adib (tanya dulu, pilihan ganda + rekomendasi)
Isi dan kebenaran data, uang, menghapus data, perlakuan yang belum pasti (`cek`), biaya baru.
Agen boleh mencatat apa yang Adib sampaikan atau bukti yang jelas; koreksi/hapus hanya atas keputusan Adib.

## Jangan diulang
- Jangan menulis ke artifact v1 (claude.ai) lagi — itu arsip baca-saja sejak migrasi.
- Jangan menulis dashboard lewat Safari/JavaScript tanpa login (penyebab HTTP 401 di v1).

## Dua kontrak di tab Pembayaran (17 Des 2026)
- `config/kontrak` = kontrak 1 (`nomor` 202609028). `config/kontrak2` = kontrak 2/ekstensi: `{nomor, mulai, akhir, plafonEUR, advanceEUR, diNepal:[[dari,sampai]], hariKerjaTambahan:[], bukanKerja:[], libur:[0], akomodasi:[{tanggal,eur}], catatan}`.
- Pembayaran kontrak 2 diberi kolom `kontrak: "202611221"`; tanpa kolom itu dianggap kontrak 1. `posisiPembayaran` hanya menghitung pembayaran kontrak 1.
- `proyeksiKontrak2` (js/aturan.js, padanan `proyeksi_kontrak2` di alat/aturan.py): hari yang sudah dicatat di tab Harian menggantikan rencana. `skenarioPelunasan`: A = sisa klaim kontrak 1 dibayar terpisah, B = ditutup dari advance kontrak 2. Ubah rencana (cuti, tanggal pulang, invoice Haven) di `config/kontrak2`, bukan di kode.
- `logharian.py tulis config|pembayaran` menggabung isi lama (sejak 17 Des); tulis sebagian aman.
