"""Normal gun: her binadan en yakin toplanma noktasina yuruyus suresi.

Calistirma: python-qgis-ltr.bat kod/1_yurume_suresi.py
Ayarlar kod/ayarlar.toml dosyasindadir. Girdi verisi degistirilmez.
"""
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

from ortak import A, HIZ, altigen_yaz, kur

N = kur()
ozet, XY, dk, bagli, yol_m, kus_m, m_xy = N.ozet, N.XY, N.dk, N.bagli, N.yol_m, N.kus_m, N.m_xy
uc, kaynak, onceki, giris, ayak = N.uc, N.kaynak, N.onceki, N.giris, N.ayak
uzak_nokta, hedef, hedef_bilgi = N.uzak_nokta, N.hedef, N.hedef_bilgi
nokta_bilgi, bina_bilgi = N.nokta_bilgi, N.bina_bilgi

d = dk[bagli]
ozet["ortanca_dk"] = round(float(np.median(d)), 2)
ozet["en_uzun_dk"] = round(float(d.max()), 2)
for s in A["harita"]["sinirlar_dk"]:
    ozet[f"yuzde_{s}_dk_icinde"] = round(float((d <= s).mean() * 100), 1)

# ----------------------------------------------------------------- 6) kontrol
ihlal = int((yol_m[bagli] < kus_m[bagli] - 0.01).sum())
ozet["kus_ucusundan_kisa_cikan_bina"] = ihlal
if len(uzak_nokta):
    disari = cKDTree(uzak_nokta).query(m_xy)[0]
    ozet["cevre_disindaki_nokta_daha_yakin_olabilecek_bina"] = int((disari[bagli] < yol_m[bagli]).sum())
ozet["yol_kus_ucusu_orani_ortanca"] = round(float(np.median(yol_m[bagli] / np.maximum(kus_m[bagli], 1))), 2)
ozet["hedef_kullanimi"] = {}
for (k, uz), h in zip(hedef_bilgi, hedef):
    ozet["hedef_kullanimi"][nokta_bilgi[k]["DESIGNACAO"]] = [int((kaynak[uc][bagli] == h).sum()), round(uz, 1)]
print(json.dumps(ozet, ensure_ascii=False, indent=1))
print("Rastgele bina kontrolu (kus ucusu dk <= yol dk olmali; elle toplanan yol = hesap olmali)")
rng = np.random.default_rng(A["kontrol"]["tohum"])
for i in rng.choice(np.flatnonzero(bagli), A["kontrol"]["rastgele_bina"], replace=False):
    n, top = uc[i], giris[i] + np.hypot(*(ayak[i] - XY[uc[i]]))
    while onceki[n] >= 0:
        top += np.hypot(*(XY[n] - XY[onceki[n]]))
        n = onceki[n]
    print(f"  OSM {bina_bilgi[i]['osm_id']}: kus ucusu {kus_m[i] / HIZ / 60:.1f} dk, yol {dk[i]:.1f} dk, "
          f"elle toplam {top / HIZ / 60:.1f} dk", "TAMAM" if kus_m[i] <= yol_m[i] and abs(top - yol_m[i]) < 1 else "HATA")
if ihlal:
    sys.exit("HATA: yol suresi kus ucusundan kisa olan bina var, sonuc kaydedilmedi")

# --------------------------------------------------- 7) altigenler (ortanca)
yazilan, gizli = altigen_yaz(A["dosya"]["sonuc_katman"], m_xy, dk)
print(f"{yazilan} altigen kaydedildi, {gizli} altigen {A['altigen']['en_az_bina']} binadan az oldugu icin gizlendi")

if "--ayrinti" in sys.argv:  # yalniz hata ayiklama icin; proje klasorune yazmayin
    np.savez(sys.argv[sys.argv.index("--ayrinti") + 1], dk=dk, osm=[x["osm_id"] for x in bina_bilgi])
