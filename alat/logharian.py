#!/usr/bin/env python3
"""Alat baris perintah Log Harian Nepal v2 — jalur tulis langsung untuk agen di Luna (Hermes).

Kunci service account TIDAK disimpan di repo dan tidak pernah dikirim lewat chat.
Lokasi bawaan: ~/.config/log-harian-nepal/kunci.json (izin 600), atau variabel LH_KUNCI.

Pasang sekali:  python3 -m pip install --user firebase-admin

Contoh:
  logharian.py ringkas
  logharian.py baca entri --sejak 2026-11-20
  logharian.py tulis entri e123 --json '{"tanggal":"2026-11-24","kategori":"makan","jumlah":850,"mataUang":"NPR","perlakuan":"oc","ket":"Lunch"}' --alasan "Adib minta catat dari notifikasi eSewa 24 Nov"
  logharian.py hapus entri e123 --alasan "duplikat dari entri e122, dikonfirmasi Adib"
  logharian.py kurs 2026-11-25 --json '{"nprPerEur":158.2,"tanggalNpr":"2026-11-25"}' --alasan "kurs harian NRB"
  logharian.py cadangkan --ke "/Users/adibasrori/Documents/Claude/Financial Report ADB/Nepal RVO 2026/Cadangan Log Harian"
  logharian.py sidik

Setiap tulisan mengisi jejak (_oleh, _waktu, _lewat, _alasan) dan menambah satu dokumen di koleksi `jejak`,
sama seperti tulisan dari halaman. Alasan wajib diisi.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aturan  # noqa: E402

KOLEKSI = ("config", "hari", "entri", "kurs", "pembayaran", "catatan")
OLEH = os.environ.get("LH_OLEH", "agen:hermes")


def klien():
    import firebase_admin
    from firebase_admin import credentials, firestore
    kunci = os.environ.get("LH_KUNCI", str(Path.home() / ".config/log-harian-nepal/kunci.json"))
    if not Path(kunci).exists():
        sys.exit(f"Kunci tidak ditemukan di {kunci}. Lihat AGEN.md bagian 'Kunci Hermes'.")
    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(kunci))
    return firestore.client(), firestore


def muat(db):
    out = {}
    for k in KOLEKSI:
        out[k] = {d.id: d.to_dict() for d in db.collection(k).stream()}
    return out


def _bersih(o):
    return {k: v for k, v in o.items() if not k.startswith("_")}


def bentuk_halaman(raw):
    """Susun data persis seperti yang dilihat halaman (lihat boot di js/app.js)."""
    cfg = _bersih(raw["config"].get("params") or {}) or None
    hari = {}
    for i, v in raw["hari"].items():
        h = dict({"tanggal": i}, **v)
        hari[v.get("tanggal") or i] = h
    entri = {i: dict({"id": i}, **v) for i, v in raw["entri"].items()}
    kurs = sorted((dict({"tanggal": i}, **v) for i, v in raw["kurs"].items()), key=lambda x: x["tanggal"])
    return cfg, hari, entri, kurs


def _json(v):
    def conv(o):
        if hasattr(o, "isoformat"):
            return o.isoformat()
        raise TypeError(type(o))
    return json.dumps(v, ensure_ascii=False, indent=1, sort_keys=True, default=conv)


def sidik_dari(cfg, hari, entri, kurs):
    h = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()  # noqa: E731
    ent = {i: {k: v for k, v in e.items() if k != "id"} for i, e in entri.items()}
    kr = {k["tanggal"]: k for k in kurs}
    return {"config": h(aturan.kanonik(cfg)), "hari": h(aturan.kanonik(hari)), "entri": h(aturan.kanonik(ent)),
            "kurs": h(aturan.kanonik(kr)), "jumlah": {"hari": len(hari), "entri": len(entri), "kurs": len(kurs)}}


CT_MATA = ("IDR", "NPR", "USD", "EUR", "SGD")


def cek_catatan(d):
    """Padanan catatanOK() di firestore.rules — dipakai jalur agen dan dashboard Buku Besar Luna."""
    import re
    if not isinstance(d.get("tanggal"), str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d["tanggal"]):
        return "tanggal harus YYYY-MM-DD"
    if d.get("arah") not in ("keluar", "masuk"):
        return "arah harus keluar/masuk"
    j = d.get("jumlah")
    if isinstance(j, bool) or not isinstance(j, (int, float)) or not j > 0 or j > 1e12:
        return "jumlah harus angka > 0"
    if d.get("mataUang") not in CT_MATA:
        return "mata uang tidak dikenal"
    if not isinstance(d.get("rekening"), str) or not 0 < len(d["rekening"]) <= 60:
        return "rekening wajib (maks. 60 karakter)"
    if not isinstance(d.get("uraian"), str) or not 0 < len(d["uraian"].strip()) <= 300:
        return "uraian wajib (maks. 300 karakter)"
    ka = d.get("kantong")
    if ka is not None and (not isinstance(ka, str) or not 0 < len(ka) <= 60):
        return "kantong maks. 60 karakter"
    ca = d.get("catatanAgen")
    if ca is not None and (not isinstance(ca, str) or len(ca) > 300):
        return "catatan untuk agen maks. 300 karakter"
    return None


def tulis(db, fs, path, body, alasan, aksi="tulis"):
    if not alasan or len(alasan.strip()) < 5:
        sys.exit("--alasan wajib diisi (siapa minta / kenapa).")
    jejak = {"_oleh": OLEH, "_waktu": fs.SERVER_TIMESTAMP, "_lewat": "cli", "_alasan": alasan.strip()}
    b = db.batch()
    ref = db.document(path)
    if aksi == "hapus":
        b.delete(ref)
    else:
        b.set(ref, dict(_bersih(body), **jejak))
    b.set(db.collection("jejak").document(), dict({"aksi": aksi, "path": path}, **jejak))
    b.commit()


def main():
    ap = argparse.ArgumentParser(description="Log Harian Nepal v2 — alat agen")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ringkas")
    sub.add_parser("sidik")
    p = sub.add_parser("baca"); p.add_argument("koleksi", choices=KOLEKSI + ("jejak",)); p.add_argument("--id"); p.add_argument("--sejak")
    p = sub.add_parser("tulis"); p.add_argument("koleksi", choices=("hari", "entri", "config", "pembayaran")); p.add_argument("id")
    p.add_argument("--json"); p.add_argument("--file"); p.add_argument("--alasan", required=True)
    p = sub.add_parser("kurs"); p.add_argument("tanggal"); p.add_argument("--json", required=True); p.add_argument("--alasan", required=True)
    p = sub.add_parser("hapus"); p.add_argument("koleksi", choices=("hari", "entri")); p.add_argument("id"); p.add_argument("--alasan", required=True)
    p = sub.add_parser("cadangkan"); p.add_argument("--ke", required=True)
    p = sub.add_parser("catatan", help="daftar catatan cepat pribadi (bawaan: draf yang belum diposting)")
    p.add_argument("--status", choices=("draf", "terposting", "batal", "semua"), default="draf")
    p = sub.add_parser("posting", help="tandai catatan sudah ditulis ke Budget Plan")
    p.add_argument("id"); p.add_argument("--ref", required=True, help="mis. \"Budget Plan ADB 2026.xlsx Nov'26!H23\"")
    p.add_argument("--alasan", required=True)
    p = sub.add_parser("catat", help="buat/ubah draf catatan cepat (dipakai dashboard Buku Besar Luna)")
    p.add_argument("--id"); p.add_argument("--json", required=True); p.add_argument("--alasan", required=True)
    p = sub.add_parser("hapus-draf", help="hapus catatan berstatus draf")
    p.add_argument("id"); p.add_argument("--alasan", required=True)
    p = sub.add_parser("akses-tambah"); p.add_argument("uid"); p.add_argument("--nama", required=True); p.add_argument("--alasan", required=True)
    a = ap.parse_args()

    db, fs = klien()
    if a.cmd in ("ringkas", "sidik"):
        cfg, hari, entri, kurs = bentuk_halaman(muat(db))
        out = aturan.ringkas(cfg, hari, entri, kurs) if a.cmd == "ringkas" else sidik_dari(cfg, hari, entri, kurs)
        print(_json(out)); return
    if a.cmd == "baca":
        if a.id:
            d = db.collection(a.koleksi).document(a.id).get(); print(_json(d.to_dict() if d.exists else None)); return
        docs = {d.id: d.to_dict() for d in db.collection(a.koleksi).stream()}
        if a.sejak:
            docs = {i: v for i, v in docs.items() if (v.get("tanggal") or i) >= a.sejak}
        print(_json(docs)); return
    if a.cmd == "tulis":
        body = json.loads(a.json if a.json else Path(a.file).read_text("utf-8"))
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        if a.koleksi == "entri":
            old = db.collection("entri").document(a.id).get()
            prev = old.to_dict() if old.exists else {}
            body = {"lampiran": [], **_bersih(prev), **body}  # perbaikan 12 Des: ubah entri lama tanpa TypeError
            body.setdefault("createdAt", prev.get("createdAt") or now)
            body["updatedAt"] = now
            for f in ("tanggal", "kategori", "jumlah", "mataUang", "perlakuan"):
                if f not in body:
                    sys.exit(f"Kolom wajib entri tidak ada: {f}")
        if a.koleksi == "hari":
            body["tanggal"] = a.id; body["updatedAt"] = now
        if a.koleksi in ("config", "pembayaran"):
            # 17 Des 2026: tulis sebagian (mis. satu kolom) tidak boleh menimpa dokumen; gabung dengan isi lama.
            ref = db.collection(a.koleksi if a.koleksi != "config" else "config").document(a.id).get()
            if ref.exists:
                body = {**_bersih(ref.to_dict()), **body}
        path = f"config/{a.id}" if a.koleksi == "config" else f"{a.koleksi}/{a.id}"
        tulis(db, fs, path, body, a.alasan); print("OK", path); return
    if a.cmd == "kurs":
        tulis(db, fs, f"kurs/{a.tanggal}", json.loads(a.json), a.alasan); print("OK kurs", a.tanggal); return
    if a.cmd == "hapus":
        tulis(db, fs, f"{a.koleksi}/{a.id}", {}, a.alasan, aksi="hapus"); print("Dihapus", a.koleksi, a.id); return
    if a.cmd == "catatan":
        docs = {d.id: d.to_dict() for d in db.collection("catatan").stream()}
        if a.status != "semua":
            docs = {i: v for i, v in docs.items() if v.get("status") == a.status}
        print(_json(dict(sorted(docs.items(), key=lambda kv: (kv[1].get("tanggal") or "", kv[0]))))); return
    if a.cmd == "catat":
        masuk = json.loads(a.json)
        if not isinstance(masuk, dict):
            sys.exit("--json harus objek")
        bidang = ("tanggal", "arah", "jumlah", "mataUang", "rekening", "uraian", "kantong", "catatanAgen")
        body = {k: masuk.get(k) for k in bidang}
        if isinstance(body["uraian"], str): body["uraian"] = body["uraian"].strip()
        if isinstance(body["catatanAgen"], str): body["catatanAgen"] = body["catatanAgen"].strip() or None
        if isinstance(body["kantong"], str): body["kantong"] = body["kantong"].strip() or None
        salah = cek_catatan(body)
        if salah:
            print(_json({"ok": False, "galat": salah})); sys.exit(2)
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        cid = a.id or ("c" + dt.datetime.now().strftime("%y%m%d%H%M%S") + os.urandom(3).hex())
        if not __import__("re").fullmatch(r"[A-Za-z0-9_-]{4,40}", cid):
            sys.exit("id tidak sah")
        snap = db.collection("catatan").document(cid).get()
        lama = snap.to_dict() if snap.exists else None
        if a.id and not lama:
            print(_json({"ok": False, "galat": "catatan tidak ditemukan"})); sys.exit(2)
        if lama and lama.get("status") != "draf":
            print(_json({"ok": False, "galat": "catatan sudah " + str(lama.get("status")) + ", tidak bisa diubah"})); sys.exit(2)
        body.update(status="draf", createdAt=(lama or {}).get("createdAt") or now, updatedAt=now)
        tulis(db, fs, f"catatan/{cid}", body, a.alasan); print(_json({"ok": True, "id": cid})); return
    if a.cmd == "hapus-draf":
        snap = db.collection("catatan").document(a.id).get()
        if not snap.exists:
            print(_json({"ok": False, "galat": "catatan tidak ditemukan"})); sys.exit(2)
        if snap.to_dict().get("status") != "draf":
            print(_json({"ok": False, "galat": "hanya draf yang bisa dihapus"})); sys.exit(2)
        tulis(db, fs, f"catatan/{a.id}", {}, a.alasan, aksi="hapus"); print(_json({"ok": True, "id": a.id})); return
    if a.cmd == "posting":
        ref = db.collection("catatan").document(a.id); snap = ref.get()
        if not snap.exists:
            sys.exit(f"Catatan {a.id} tidak ada.")
        cur = snap.to_dict()
        if cur.get("status") != "draf":
            sys.exit(f"Catatan {a.id} berstatus {cur.get('status')!r}, bukan draf — tidak diposting ulang.")
        if not a.ref.strip():
            sys.exit("--ref wajib berisi sel tujuan di Budget Plan.")
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        body = dict(_bersih(cur), status="terposting", postingRef=a.ref.strip(), dipostingOleh=OLEH, dipostingWaktu=now, updatedAt=now)
        tulis(db, fs, f"catatan/{a.id}", body, a.alasan); print("Terposting", a.id, "→", a.ref.strip()); return
    if a.cmd == "akses-tambah":
        tulis(db, fs, f"akses/{a.uid}", {"nama": a.nama}, a.alasan); print("Akses ditambahkan", a.uid); return
    if a.cmd == "cadangkan":
        raw = muat(db)
        stamp = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=45))).strftime("%Y-%m-%d %H%M")
        out = {"dibuat": dt.datetime.now(dt.timezone.utc).isoformat(), "sumber": "Firestore log-harian-nepal (v2)",
               "koleksi": {k: [{"id": i, "data": v} for i, v in sorted(raw[k].items())] for k in KOLEKSI}}
        p = Path(a.ke) / f"Log Harian v2 {stamp}.json"
        p.write_text(_json(out), "utf-8"); print("Cadangan:", p); return


if __name__ == "__main__":
    main()
