"""Deprem senaryolari: dar sokaklar kapanirsa yuruyus suresi nasil degisir?

Calistirma: python-qgis-ltr.bat kod/3_senaryolar.py
Bir senaryo calismasidir; sokaklarin gercekten kapanacagini tahmin etmez.
"""
import collections
import re
import sys

import numpy as np
import shapely
from osgeo import ogr

from ortak import A, altigen_yaz, katman, katman_yaz, kur, seviye

G = A["genislik"]
N = kur()
XY, PN, parcalar, etiket = N.XY, N.PN, N.parcalar, N.etiket

# ------------------------------------------------- 1) sokak genisligi olcumu
bb, bg = katman("binalar", ["building", "location", "layer"])
duvar = np.array([b["building"] not in G["sayilmayan_yapilar"] and b["location"] != "underground"
                  and not (b["layer"] or "0").startswith("-") for b in bb])
bg = bg[duvar]
agac = shapely.STRtree(bg)
cizgi = np.array([shapely.LineString(XY[ids]) for _, ids in parcalar], dtype=object)
boy = shapely.length(cizgi)
adet = np.maximum(1, np.round(boy / G["ornek_araligi_m"]).astype(int))
op = np.repeat(np.arange(len(cizgi)), adet)  # her olcumun yol parcasi
sira = np.arange(len(op)) - np.repeat(np.cumsum(adet) - adet, adet)
yer = (sira + 0.5) * boy[op] / adet[op]
onokta = shapely.line_interpolate_point(cizgi[op], yer)
oxy = shapely.get_coordinates(onokta)
yon = (shapely.get_coordinates(shapely.line_interpolate_point(cizgi[op], np.minimum(yer + 0.5, boy[op])))
       - shapely.get_coordinates(shapely.line_interpolate_point(cizgi[op], np.maximum(yer - 0.5, 0))))
yon /= np.maximum(np.hypot(*yon.T), 1e-9)[:, None]
dik = np.stack([-yon[:, 1], yon[:, 0]], axis=1)


def bak(isaret):
    """Yola dik bir yana bakip ilk binaya uzakligi verir (yoksa sonsuz)."""
    isin = shapely.linestrings(np.stack([oxy, oxy + isaret * G["bakis_m"] * dik], axis=1))
    i, b = agac.query(isin, predicate="intersects")
    u = np.full(len(oxy), np.inf)
    np.minimum.at(u, i, shapely.distance(onokta[i], shapely.intersection(isin[i], bg[b])))
    return u


sol, sag = bak(1), bak(-1)
icinde = np.zeros(len(op), bool)
icinde[agac.query(onokta, predicate="within")[0]] = True
mt = shapely.STRtree(N.zemin_meydan)
meydanda = np.zeros(len(op), bool)
meydanda[mt.query(onokta, predicate="within")[0]] = True
iki = np.isfinite(sol) & np.isfinite(sag) & ~icinde
hic = np.isinf(sol) & np.isinf(sag) & ~icinde


def topla(maske):
    return np.bincount(op, weights=maske, minlength=len(cizgi))


n_iki, n_hic, n_ic, n_mey = topla(iki), topla(hic), topla(icinde), topla(meydanda)
n_dis = adet - n_ic  # bina icine dusmeyen olcumler
genislik = np.full(len(cizgi), np.nan)
durum = []
for i, (w, _) in enumerate(parcalar):
    e = etiket[w]
    if e["tunnel"] == "building_passage":
        d = "bina alti gecit"
    elif seviye(e) != "0":
        d = "kopru, tunel veya baska kat"
    elif n_mey[i] * 2 > adet[i]:
        d = "meydan ici"
    elif n_ic[i] * 2 > adet[i]:
        d = "bina cizimiyle cakisiyor"  # olculemez, acik birakilir
    elif n_iki[i] * 2 >= n_dis[i]:
        d = "olculdu"
    else:
        d = "acik alan" if n_hic[i] * 2 >= n_dis[i] - n_iki[i] else "tek yaninda bina"
    durum.append(d)
durum = np.array(durum)
olculdu = durum == "olculdu"
top = np.where(iki, sol + sag, np.nan)
for i, t in zip(range(len(cizgi)), np.split(top, np.cumsum(adet)[:-1])):
    if olculdu[i]:
        genislik[i] = np.nanmedian(t)
gecit = durum == "bina alti gecit"
alanda = shapely.intersects(N.calisma, cizgi)
print("yol parcasi:", len(cizgi), "olcum:", len(op))
for d, n in collections.Counter(durum).most_common():
    m = durum == d
    print(f"  {d}: {n} parca, {boy[m].sum() / 1000:.1f} km | calisma alaninda {(m & alanda).sum()} parca")
a = olculdu & alanda
print("calisma alaninda genislik dilimleri (10,25,50,75,90):", np.percentile(genislik[a], [10, 25, 50, 75, 90]).round(1))

# OSM'de yazan genislikle karsilastirma (OSM cogu zaman yalniz arac yolunu yazar)
fark = collections.defaultdict(list)
for i in np.flatnonzero(olculdu):
    e = etiket[parcalar[i][0]]
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*m?\s*", e["width"] or "")
    if m:
        t = "kaldirim/yaya yolu/merdiven" if e["highway"] in G["kaldirim_turleri"] else "sokak"
        fark[t].append((parcalar[i][0], float(m[1].replace(",", ".")), genislik[i]))
for t, x in fark.items():
    x = np.array(x)
    f = x[:, 2] - x[:, 1]
    print(f"OSM karsilastirma, {t}: {len(x)} parca ({len(set(x[:, 0]))} yol), OSM ortanca {np.median(x[:, 1]):.1f} m, "
          f"olcum ortanca {np.median(x[:, 2]):.1f} m, fark ortanca {np.median(f):.1f} m, "
          f"olcum daha dar cikan {(f < -0.5).sum()}")

# ------------------------------------------------------------- 2) senaryolar
bagli, nb = N.bagli, len(N.dk)
grup_adlari = ["ulasiyor", "sokagi_kapali", "yolu_kesik"]
tablo = [("Normal gün", None, 0, 0, int(bagli.sum()), 0, 0, int((~bagli).sum()),
          int((N.dk <= 10).sum()), float(np.nanmedian(N.dk)), 0.0)]
kapanan, once_dk, once_kapali = {}, N.dk, np.zeros(len(cizgi), bool)
altigen_yaz(A["dosya"]["sonuc_katman"], N.m_xy, N.dk)
for s in A["senaryo"]:
    kapali = gecit | (olculdu & (np.nan_to_num(genislik, nan=np.inf) < s["dar_m"]))
    kapanan[s["ad"]] = kapali
    kenar_acik = ~((PN >= 0) & kapali[PN])
    kendi = bagli & ~kenar_acik[N.yakin]  # binanin normal gunde baglandigi yol
    dk, _ = N.sureler(kenar_acik)
    dk[kendi] = np.inf
    ulasan = bagli & np.isfinite(dk)
    kesik = bagli & ~kendi & ~ulasan
    # kontrol: kapanan sokaklar ic ice, sure kisalmaz, ulasan artmaz
    assert not (once_kapali & ~kapali).any(), "onceki senaryoda kapali sokak acilmis"
    assert not (dk[bagli] < once_dk[bagli] - 1e-6).any(), "suresi kisalan bina var"
    assert not (ulasan & ~np.isfinite(once_dk)).any(), "agirlasan senaryoda yeni ulasan bina var"
    assert ulasan.sum() + kendi.sum() + kesik.sum() + (~bagli).sum() == nb
    once_dk, once_kapali = dk, kapali
    tablo.append((s["baslik"], s["dar_m"], int((kapali & alanda).sum()), round(boy[kapali & alanda].sum() / 1000, 2),
                  int(ulasan.sum()), int(kendi.sum()), int(kesik.sum()), int((~bagli).sum()),
                  int((dk <= 10).sum()), float(np.median(dk[ulasan])) if ulasan.any() else None,
                  float(np.median((dk - N.dk)[ulasan])) if ulasan.any() else None))
    y, g = altigen_yaz(f"senaryo_{s['ad']}_altigen", N.m_xy, dk, dict(zip(grup_adlari, (ulasan, kendi, kesik))))
    kapali_hedef = []
    for (k, _), h in zip(N.hedef_bilgi, N.hedef):  # noktanin bagli oldugu yolun hepsi kapaliysa
        komsu = np.concatenate([N.U[N.V == h], N.V[N.U == h]])
        degen = (np.isin(N.U, komsu) | np.isin(N.V, komsu)) & (N.U != h) & (N.V != h)
        if not kenar_acik[degen].any():
            kapali_hedef.append(N.nokta_bilgi[k]["DESIGNACAO"])
    print(f"{s['baslik']}: {y} altigen ({g} gizli); en cok ek sure {np.max((dk - N.dk)[ulasan]):.1f} dk; "
          f"kendi sokagi kapali toplanma noktalari: {kapali_hedef}")
print("KONTROL TAMAM: ulasan artmiyor, hicbir binanin suresi kisalmiyor")

ST = ["senaryo", "dar_m", "kapali_parca", "kapali_km", "ulasiyor", "sokagi_kapali", "yolu_kesik", "baglanamayan",
      "on_dk_icinde", "ortanca_dk", "ortanca_ek_dk"]
print(" | ".join(ST))
for t in tablo:
    print(t[0], t[1], t[2], t[3], *(f"{x} (%{100 * x / nb:.1f})" for x in t[4:9]), *(None if x is None else round(x, 2) for x in t[9:]),
          sep=" | ")

# ---------------------------------------------------------------- 3) kaydet
ti = {"senaryo": ogr.OFTString, **{k: ogr.OFTReal for k in ("dar_m", "kapali_km", "ortanca_dk", "ortanca_ek_dk")}}
katman_yaz("senaryo_ozet", ogr.wkbNone, [(k, ti.get(k, ogr.OFTInteger)) for k in ST], [(None, t) for t in tablo])
alan = [("osm_id", ogr.OFTInteger64), ("ad", ogr.OFTString), ("tur", ogr.OFTString), ("durum", ogr.OFTString),
        ("genislik_m", ogr.OFTReal), ("olcum_sayisi", ogr.OFTInteger), ("osm_genislik", ogr.OFTString),
        *((f"kapali_{s['ad']}", ogr.OFTInteger) for s in A["senaryo"])]
katman_yaz("sokak_genisligi", ogr.wkbLineString, alan, [
    (cizgi[i], [w, etiket[w]["name"], etiket[w]["highway"], str(durum[i]),
                None if np.isnan(genislik[i]) else round(float(genislik[i]), 2), int(n_iki[i]), etiket[w]["width"],
                *(int(kapanan[s["ad"]][i]) for s in A["senaryo"])]) for i, (w, _) in enumerate(parcalar)])

if "--ayrinti" in sys.argv:  # yalniz hata ayiklama icin; proje klasorune yazmayin
    np.savez(sys.argv[sys.argv.index("--ayrinti") + 1], op=op, oxy=oxy, dik=dik, sol=sol, sag=sag, iki=iki, ic=icinde,
             genislik=genislik, durum=durum, alanda=alanda, boy=boy, wkb=shapely.to_wkb(cizgi).astype(object),
             osm=np.array([w for w, _ in parcalar]), ad=np.array([etiket[w]["name"] or "" for w, _ in parcalar]),
             tur=np.array([etiket[w]["highway"] for w, _ in parcalar]), n_iki=n_iki, n_hic=n_hic, n_ic=n_ic, adet=adet,
             ortulu=np.array([etiket[w]["covered"] or "" for w, _ in parcalar]), yakin_parca=PN[N.yakin], bagli=bagli)