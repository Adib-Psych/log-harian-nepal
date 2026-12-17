"""Buku aturan Log Harian Nepal (padanan Python dari js/aturan.js).

Dikunci bersama oleh tes/vektor.json: ubah kedua berkas bersamaan, lalu jalankan
`node tes/tes_aturan.mjs` dan `python3 tes/tes_aturan.py`.
"""
import json
import math

BILL = {"kerja", "remote", "travel"}


def pick(kurs, d, f):
    v = None
    for k in kurs:
        if k["tanggal"] <= d and k.get(f):
            v = k
        elif k["tanggal"] > d:
            break
    if v is None:
        v = next((k for k in kurs if k.get(f)), None)
    return v


def rate_for(kurs, cfg, d):
    cfg = cfg or {}
    n, i, u = pick(kurs, d, "nprPerEur"), pick(kurs, d, "idrPerEur"), pick(kurs, d, "usdPerEur")
    return {
        "npr": n["nprPerEur"] if n else cfg.get("nprPerEur") or 0,
        "idr": i["idrPerEur"] if i else cfg.get("idrPerEur") or 0,
        "usd": u["usdPerEur"] if u else cfg.get("usdPerEur") or 0,
    }


def to_eur(kurs, cfg, a, cur, d):
    """None = tidak ada kurs (mis. SGD); jangan dianggap nol biaya."""
    r = rate_for(kurs, cfg, d)
    if cur == "EUR":
        return a
    key = {"NPR": "npr", "IDR": "idr", "USD": "usd"}.get(cur)
    if key is None or not r[key]:
        return None
    return a / r[key]


def lokasi_malam(hari, cfg, d):
    h = hari.get(d)
    if h and h.get("lokasi"):
        return h["lokasi"]
    return "ktm" if cfg and d >= cfg["tiba"] else "luar"


def jatah_eur(hari, cfg, d):
    if not cfg:
        return 0
    lok = lokasi_malam(hari, cfg, d)
    return cfg["ocKtm"] if lok == "ktm" else cfg["ocNepal"] if lok == "nepal" else 0


def round2(n):
    # sama dengan Math.round(n*100)/100 di JS (pembulatan setengah ke atas)
    return math.floor(n * 100 + 0.5) / 100


def ringkas(cfg, hari, entri, kurs):
    """hari: {tanggal: dict}; entri: {id: dict}; kurs: list terurut naik (tiap item punya 'tanggal')."""
    mentah, eur, tanpa = {}, {}, []
    for eid, e in sorted(entri.items()):
        k = f"{e['perlakuan']}|{e['mataUang']}"
        mentah[k] = round2(mentah.get(k, 0) + float(e.get("jumlah") or 0))
        v = to_eur(kurs, cfg, float(e.get("jumlah") or 0), e["mataUang"], e["tanggal"])
        if v is None:
            tanpa.append(eid)
        else:
            eur[e["perlakuan"]] = eur.get(e["perlakuan"], 0) + v
    eur = {p: round2(v) for p, v in eur.items()}
    hari_set = set(hari) | {e["tanggal"] for e in entri.values()}
    jatah = sum(jatah_eur(hari, cfg, d) for d in hari_set)
    return {
        "jumlahHari": len(hari), "jumlahEntri": len(entri), "jumlahKurs": len(kurs),
        "billable": sum(1 for h in hari.values() if h.get("jenis") in BILL),
        "jatahEUR": round2(jatah), "mentah": mentah, "eur": eur, "tanpaKurs": sorted(tanpa),
    }


def _num(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v.is_integer() and abs(v) < 1e21:
            return str(int(v))
        return repr(v)
    raise TypeError(v)


def kanonik(v):
    """Sama dengan kanonik() di js/aturan.js: kunci terurut, kolom berawalan '_' diabaikan."""
    if isinstance(v, list):
        return "[" + ",".join(kanonik(x) for x in v) + "]"
    if isinstance(v, dict):
        ks = sorted(k for k in v if not k.startswith("_"))
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + kanonik(v[k]) for k in ks) + "}"
    if v is None:
        return "null"
    if isinstance(v, (bool, int, float)):
        return _num(v)
    return json.dumps(v, ensure_ascii=False)


# ---------- Pembayaran & proyeksi (padanan js/aturan.js) ----------
def proyeksi_sisa(hari, kontrak, cfg):
    import datetime as _dt
    fee = (cfg or {}).get("feePerDay") or 0
    libur = set(kontrak.get("libur", [0]))
    out = {"feeTercatat": 0, "feePerkiraan": 0, "hariTanpaCatatan": 0, "ocEUR": 0, "ocHari": 0}
    d = _dt.date.fromisoformat(kontrak["invoiceSampai"]) + _dt.timedelta(days=1)
    akhir = _dt.date.fromisoformat(kontrak["akhir"])
    while d <= akhir:
        s = d.isoformat(); h = hari.get(s)
        if h and h.get("jenis"):
            if h["jenis"] in BILL: out["feeTercatat"] += 1
        else:
            out["hariTanpaCatatan"] += 1
            js_day = (d.weekday() + 1) % 7  # JS: Minggu = 0
            if s == kontrak["akhir"] or js_day not in libur: out["feePerkiraan"] += 1
        j = jatah_eur(hari, cfg, s)
        if j: out["ocEUR"] += j; out["ocHari"] += 1
        d += _dt.timedelta(days=1)
    out["feeEUR"] = (out["feeTercatat"] + out["feePerkiraan"]) * fee
    out["akomodasiEUR"] = kontrak.get("akomodasiProyeksiEUR") or 0
    out["lainEUR"] = kontrak.get("lainProyeksiEUR") or 0
    out["totalEUR"] = round2(out["feeEUR"] + out["ocEUR"] + out["akomodasiEUR"] + out["lainEUR"])
    return out


def posisi_pembayaran(pembayaran, kontrak, sisa):
    # Pembayaran milik kontrak lain (mis. advance ekstensi 202611221) tidak ikut posisi kontrak ini.
    nomor = kontrak.get("nomor")
    lst = sorted((p for p in pembayaran if not p.get("kontrak") or not nomor or p.get("kontrak") == nomor),
                 key=lambda p: p.get("urut") or 0)
    dibayar = sum(p.get("jumlahEUR") or 0 for p in lst if p.get("status") == "dibayar")
    diajukan = sum(p.get("jumlahEUR") or 0 for p in lst if p.get("status") == "diajukan")
    ter = [p for p in lst if p.get("totalBiayaEUR")]
    biaya = ter[-1]["totalBiayaEUR"] if ter else dibayar + diajukan
    total = round2(biaya + sisa["totalEUR"])
    return {"dibayar": round2(dibayar), "diajukan": round2(diajukan), "biayaTerinvoice": biaya, "proyeksiTotal": total,
            "invoiceAkhir": round2(total - dibayar - diajukan), "ruangPlafon": round2(kontrak["plafonEUR"] - total)}


def proyeksi_kontrak2(hari, k2, cfg, targets=()):
    """Padanan js proyeksiKontrak2 (kontrak ekstensi: hari tercatat + rencana)."""
    import datetime as _dt
    fee = (cfg or {}).get("feePerDay") or 0
    oc = (cfg or {}).get("ocKtm") or 0
    libur = set(k2.get("libur") or [0])
    tambah = set(k2.get("hariKerjaTambahan") or [])
    bukan = set(k2.get("bukanKerja") or [])
    ako = {}
    for a in k2.get("akomodasi") or []:
        ako[a["tanggal"]] = ako.get(a["tanggal"], 0) + (a.get("eur") or 0)
    def di_nepal(d):
        return any(a <= d <= b for a, b in (k2.get("diNepal") or []))
    out = {"feeHari": 0, "feeTercatat": 0, "ocMalam": 0, "ocEUR": 0, "akomodasiEUR": 0, "impas": [None] * len(targets)}
    kum = 0
    t = _dt.date.fromisoformat(k2["mulai"]); end = _dt.date.fromisoformat(k2["akhir"])
    while t <= end:
        d = t.isoformat(); h = hari.get(d)
        js_dow = (t.weekday() + 1) % 7  # Minggu = 0 seperti getUTCDay()
        if h and h.get("jenis"):
            kerja = h["jenis"] in BILL; j = jatah_eur(hari, cfg, d)
            if kerja:
                out["feeTercatat"] += 1
        else:
            n = di_nepal(d)
            kerja = d in tambah or (n and js_dow not in libur and d not in bukan)
            j = oc if n else 0
        if kerja:
            out["feeHari"] += 1
        if j:
            out["ocMalam"] += 1; out["ocEUR"] += j
        a = ako.get(d, 0); out["akomodasiEUR"] += a
        kum += (fee if kerja else 0) + j + a
        for i, x in enumerate(targets):
            if out["impas"][i] is None and kum >= x:
                out["impas"][i] = d
        t += _dt.timedelta(days=1)
    out["feeEUR"] = out["feeHari"] * fee
    out["ocEUR"] = round2(out["ocEUR"]); out["akomodasiEUR"] = round2(out["akomodasiEUR"])
    out["totalEUR"] = round2(out["feeEUR"] + out["ocEUR"] + out["akomodasiEUR"])
    return out


def skenario_pelunasan(k1_akhir, advance, k2_total):
    A = {"k1Dibayar": round2(k1_akhir), "advanceUntukK2": round2(advance), "pelunasanK2": round2(k2_total - advance)}
    sisa = round2(advance - k1_akhir)
    B = {"k1Dibayar": 0, "advanceUntukK2": sisa, "pelunasanK2": round2(k2_total - sisa)}
    A["masihDiterima"] = round2(A["k1Dibayar"] + advance + A["pelunasanK2"])
    B["masihDiterima"] = round2(advance + B["pelunasanK2"])
    return {"A": A, "B": B}
