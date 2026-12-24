"""Ortak islemler: yol agi, bina baglantilari ve altigenler.

Normal gun ve deprem senaryolari ayni agi kullansin diye tek yerdedir.
"""
import collections
import json
import pathlib
import tomllib
from types import SimpleNamespace

import numpy as np
import shapely
from osgeo import ogr, osr
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

ogr.UseExceptions()
osr.UseExceptions()
KOK = pathlib.Path(__file__).resolve().parent.parent
A = tomllib.loads((KOK / "kod/ayarlar.toml").read_text(encoding="utf-8"))
HIZ = A["yurume"]["hiz_m_sn"]
SINIR = A["yurume"]["en_fazla_baglanti_m"]


def srs(epsg):
    s = osr.SpatialReference()
    s.ImportFromEPSG(epsg)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return s


HEDEF = srs(A["sehir"]["epsg"])
DONUSUM = osr.CoordinateTransformation(srs(4326), HEDEF)


def metreye(lonlat):
    return np.array(DONUSUM.TransformPoints(np.asarray(lonlat).tolist()))[:, :2]


def katman(ad, alanlar):
    ds = ogr.Open(str(KOK / A["dosya"]["veri"]))
    sonuc = [({k: f[k] for k in alanlar}, shapely.from_wkb(bytes(f.GetGeometryRef().ExportToWkb())))
             for f in ds.GetLayerByName(ad)]
    return [s[0] for s in sonuc], np.array([s[1] for s in sonuc], dtype=object)


def seviye(e):
    """Yolun kati: 0 = zemin. Zemin olmayan yola bina baglanmaz, meydan icinden gecilmez."""
    if e["indoor"] in ("yes", "room"):
        return "ic"
    if e["layer"] not in (None, "0"):
        return e["layer"]
    if e["tunnel"] not in (None, "no", "building_passage"):
        return "tunel"
    if e["bridge"] not in (None, "no"):
        return "kopru"
    return "0"


def kur():
    """Yol agini kurar, noktalari ve binalari baglar, normal gun surelerini hesaplar."""
    # ---------------------------------------------------------------- 1) yol agi
    ALAN = ["osm_id", "osm_tur", "name", "width", "covered", "highway", "access", "foot", "sidewalk", "tunnel", "bridge", "layer", "indoor"]
    yol_bilgi, _ = katman("yurunebilir_yollar", ALAN)
    ozet = collections.OrderedDict()
    secili, etiket, yollar = {}, {}, []
    for e in yol_bilgi:
        if e["access"] in A["yurume"]["haric_erisim"] and e["foot"] not in ("yes", "designated"):
            ozet["musteriye_ozel_yol_cikarildi"] = ozet.get("musteriye_ozel_yol_cikarildi", 0) + 1
        elif (e["highway"] in A["yurume"]["haric_arac_tuneli"] and seviye(e) != "0" and e["tunnel"] == "yes"
              and e["foot"] not in ("yes", "designated") and e["sidewalk"] in (None, "no", "none")):
            ozet["arac_tuneli_cikarildi"] = ozet.get("arac_tuneli_cikarildi", 0) + 1
        else:
            secili[e["osm_id"]] = (seviye(e), e["highway"])
            etiket[e["osm_id"]] = e

    no, lonlat, U, V, SV = {}, [], [], [], []
    dugum_sev = collections.defaultdict(set)
    merdiven_disi = set()
    bulunan = 0
    for e in json.loads((KOK / A["dosya"]["ham_yollar"]).read_text(encoding="utf-8"))["elements"]:
        if e["id"] not in secili:
            continue
        bulunan += 1
        s, tur = secili[e["id"]]
        ids = []
        for n, p in zip(e["nodes"], e["geometry"]):
            if n not in no:  # ayni OSM dugumu = gercek baglanti; geometrik kesisme baglanti DEGILDIR
                no[n] = len(lonlat)
                lonlat.append((p["lon"], p["lat"]))
            ids.append(no[n])
            dugum_sev[no[n]].add(s)
            if tur != "steps":
                merdiven_disi.add(no[n])
        yollar.append((e["id"], ids))
        U += ids[:-1]
        V += ids[1:]
        SV += [s == "0"] * (len(ids) - 1)
    assert bulunan == len(secili), "ham dosyada bulunamayan yol var"
    XY = metreye(lonlat)
    yol_dugum = len(XY)

    # ------------------------------------------------------- 2) toplanma noktalari
    b = A["alan"]
    kutu = shapely.segmentize(shapely.box(b["bati"], b["guney"], b["dogu"], b["kuzey"]), 0.0005)
    calisma = shapely.Polygon(metreye(shapely.get_coordinates(kutu)))
    cevre = calisma.buffer(b["cevre_m"])
    nokta_bilgi, nokta_g = katman("toplanma_noktalari", ["ORDEM", "NOME", "DESIGNACAO"])
    icte = shapely.covers(cevre, nokta_g)
    uzak_nokta = shapely.get_coordinates(nokta_g[~icte])
    nokta_bilgi = [n for n, i in zip(nokta_bilgi, icte) if i]
    nokta_g = nokta_g[icte]
    nokta_xy = shapely.get_coordinates(nokta_g)

    # ------------------------------------------- 3) meydanlar: icinden duz yurunur
    alan_bilgi, alan_g = katman("yurunebilir_alanlar", ALAN)
    agac = cKDTree(XY)
    XY = [tuple(p) for p in XY]
    meydan_dugum, zemin_meydan = set(), []
    nokta_dugum = {}
    for e, cok in zip(alan_bilgi, alan_g):
        if e["access"] in A["yurume"]["haric_erisim"]:
            continue
        s = seviye(e)
        for p in shapely.get_parts(cok):
            kenar = []  # meydan dugumleri
            hal_no = []
            for halka in [p.exterior, *p.interiors]:
                c = shapely.get_coordinates(shapely.segmentize(halka, A["yurume"]["meydan_kenar_araligi_m"]))[:-1]
                d, j = agac.query(c)
                ids = []
                for (x, y), dd, jj in zip(c, d, j):
                    if dd < 0.01:
                        meydan_dugum.add(int(jj))
                        ids.append(int(jj))  # OSM'de yolla paylasilan dugum
                    else:
                        XY.append((x, y))
                        ids.append(len(XY) - 1)
                hal_no.append(ids)
                kenar += ids
            # meydanin icinde kalan, ayni kattaki yol dugumleri (alt/ust gecit ve merdiven ucu haric)
            x0, y0, x1, y1 = p.bounds
            aday = agac.query_ball_point(((x0 + x1) / 2, (y0 + y1) / 2), np.hypot(x1 - x0, y1 - y0) / 2 + 1)
            aday = [i for i in aday if dugum_sev[i] == {s} and i in merdiven_disi]
            if aday:
                icinde = shapely.contains_xy(p, np.array([XY[i] for i in aday]))
                kenar += [i for i, t in zip(aday, icinde) if t]
            if s == "0":
                zemin_meydan.append(p)
                for k, g in enumerate(nokta_g):
                    if p.covers(g):
                        if k not in nokta_dugum:
                            XY.append(tuple(nokta_xy[k]))
                            nokta_dugum[k] = len(XY) - 1
                        kenar.append(nokta_dugum[k])
            kenar = np.array(sorted(set(kenar)))
            k_xy = np.array([XY[i] for i in kenar])
            i, j = np.triu_indices(len(kenar), 1)
            genis = p.buffer(0.05)
            shapely.prepare(genis)
            gorur = shapely.covers(genis, shapely.linestrings(np.stack([k_xy[i], k_xy[j]], axis=1)))
            U += kenar[i[gorur]].tolist()
            V += kenar[j[gorur]].tolist()
            SV += [s == "0"] * int(gorur.sum())
            for ids in hal_no:
                U += ids
                V += ids[1:] + ids[:1]
                SV += [s == "0"] * len(ids)

    # yol parcasi = iki kavsak (veya meydan kenari) arasindaki yol
    gecis = collections.Counter(n for _, ids in yollar for n in ids)
    parcalar, PN = [], []  # PN: her ag kenarinin yol parcasi, -1 = meydan ici
    for w, ids in yollar:
        ilk = 0
        for i in range(1, len(ids)):
            PN.append(len(parcalar))
            if i == len(ids) - 1 or gecis[ids[i]] > 1 or ids[i] in meydan_dugum:
                parcalar.append((w, ids[ilk:i + 1]))
                ilk = i
    PN = np.array(PN + [-1] * (len(U) - len(PN)))

    XY = np.array(XY)
    U, V, SV = np.array(U), np.array(V), np.array(SV)


    def uzunluk(u, v):
        return np.maximum(np.hypot(*(XY[u] - XY[v]).T), 0.001)


    def ag(u, v):
        """Ayni iki dugum arasinda birden cok kenar varsa en kisasi (scipy yoksa toplar)."""
        a, c = np.minimum(u, v), np.maximum(u, v)
        t = a != c
        k = np.unique(np.stack([a[t], c[t]], 1), axis=0)
        return coo_matrix((uzunluk(k[:, 0], k[:, 1]), (k[:, 0], k[:, 1])), shape=(len(XY),) * 2).tocsr()


    # ------------------------------- 4) kopuk parcalar: yalniz en buyuk ag kullanilir
    _, parca = connected_components(ag(U, V), directed=False)
    ana = np.bincount(parca).argmax()
    baglanir = SV & (parca[U] == ana)
    yol_dugumleri = parca[:yol_dugum]
    ozet["yol_dugumu"] = yol_dugum
    ozet["ana_ag_disinda_kalan_yol_dugumu"] = int((yol_dugumleri != ana).sum())

    # toplanma noktalarini aga bagla (noktanin dustugu yerde yol parcasini bol)
    kenar_i = np.flatnonzero(baglanir)
    agac_k = shapely.STRtree(shapely.linestrings(np.stack([XY[U[kenar_i]], XY[V[kenar_i]]], axis=1)))
    ek_xy, ek_u, ek_v, ek_p = [], [], [], []
    hedef, hedef_bilgi, baglanmayan = [], [], []
    for k, g in enumerate(nokta_g):
        if k in nokta_dugum and parca[nokta_dugum[k]] == ana:
            hedef.append(nokta_dugum[k])
            hedef_bilgi.append((k, 0.0))
            continue
        q, d = agac_k.query_nearest(g, return_distance=True, all_matches=False)
        if d[0] > SINIR:
            baglanmayan.append((nokta_bilgi[k]["DESIGNACAO"], round(float(d[0]), 1)))
            continue
        kk = kenar_i[q[0]]
        ek = agac_k.geometries[q[0]]
        ayak = shapely.get_coordinates(ek.interpolate(ek.project(g)))[0]
        n = len(XY) + len(ek_xy)
        ek_xy += [ayak, nokta_xy[k]]
        ek_u += [n, n, n]
        ek_v += [U[kk], V[kk], n + 1]
        ek_p += [PN[kk], PN[kk], -1]
        hedef.append(n + 1)
        hedef_bilgi.append((k, float(d[0])))
    if ek_xy:
        XY = np.vstack([XY, ek_xy])
        U, V, PN = np.concatenate([U, ek_u]), np.concatenate([V, ek_v]), np.concatenate([PN, ek_p])
        # noktanin ayagindan uclara giden parcalar da bina baglantisina acik; noktanin kendi baglantisi degil
        baglanir = np.concatenate([baglanir, np.tile([True, True, False], len(ek_u) // 3)])
    ozet["cevredeki_toplanma_noktasi"] = len(nokta_g)
    ozet["baglanamayan_toplanma_noktasi"] = baglanmayan

    G = ag(U, V)
    mesafe, onceki, kaynak = dijkstra(G, directed=False, indices=hedef, min_only=True, return_predecessors=True)

    # ------------------------------------------------------------------ 5) binalar
    bina_bilgi, bina_g = katman("binalar", ["osm_id", "building"])
    sec = shapely.intersects(calisma, bina_g)
    bina_g = bina_g[sec]
    bina_bilgi = [x for x, t in zip(bina_bilgi, sec) if t]
    merkez = shapely.centroid(bina_g)
    m_xy = shapely.get_coordinates(merkez)


    def en_yakin(maske):
        ki = np.flatnonzero(maske)
        t = shapely.STRtree(shapely.linestrings(np.stack([XY[U[ki]], XY[V[ki]]], axis=1)))
        (bi, k), d = t.query_nearest(bina_g, return_distance=True, all_matches=False)
        sira = np.argsort(bi)
        return ki[k[sira]], d[sira]


    yakin, bina_d = en_yakin(baglanir)
    SV2 = np.concatenate([SV, baglanir[len(SV):]])
    _, ham_d = en_yakin(SV2)
    bagli = bina_d <= SINIR
    u, v = U[yakin], V[yakin]
    cizgi = shapely.linestrings(np.stack([XY[u], XY[v]], axis=1))
    boyunca = shapely.line_locate_point(cizgi, merkez)
    ayak = shapely.get_coordinates(shapely.line_interpolate_point(cizgi, boyunca))
    giris = np.hypot(*(m_xy - ayak).T)  # bina ortasindan yola duz cizgi
    d_u, d_v = mesafe[u] + boyunca, mesafe[v] + shapely.length(cizgi) - boyunca
    uc = np.where(d_u <= d_v, u, v)
    yol_m = giris + np.minimum(d_u, d_v)
    yol_m[~bagli] = np.nan
    assert np.isfinite(yol_m[bagli]).all(), "ana agda olup hedefe ulasamayan bina var"
    dk = yol_m / HIZ / 60


    def sureler(acik):
        """Yalniz acik kenarlarla, binalarin baglantisini degistirmeden sure (dk) ve hedef."""
        m, _, kay = dijkstra(ag(U[acik], V[acik]), directed=False, indices=hedef, min_only=True,
                             return_predecessors=True)
        a, c = m[u] + boyunca, m[v] + shapely.length(cizgi) - boyunca
        return np.where(bagli, giris + np.minimum(a, c), np.nan) / HIZ / 60, kay[np.where(a <= c, u, v)]


    hedef_xy = XY[kaynak[uc]]
    kus_m = np.hypot(*(m_xy - hedef_xy).T)

    ozet["bina"] = len(bina_g)
    ozet["baglanan_bina"] = int(bagli.sum())
    ozet["baglanamayan_bina"] = int((~bagli).sum())
    ozet["en_yakin_yolu_kopuk_oldugu_icin_baska_yola_baglanan_bina"] = int((bagli & (bina_d - ham_d > 1)).sum())
    return SimpleNamespace(
        XY=XY, U=U, V=V, PN=PN, parcalar=parcalar,
        etiket=etiket, zemin_meydan=zemin_meydan, hedef=hedef, hedef_bilgi=hedef_bilgi, nokta_bilgi=nokta_bilgi,
        uzak_nokta=uzak_nokta, onceki=onceki, kaynak=kaynak, bina_bilgi=bina_bilgi, m_xy=m_xy,
        yakin=yakin, bagli=bagli, bina_d=bina_d, giris=giris, ayak=ayak,
        uc=uc, yol_m=yol_m, dk=dk, kus_m=kus_m, calisma=calisma,
        sureler=sureler, ozet=ozet)



def altigen_no(m_xy):
    """Her noktanin icinde oldugu altigenin merkezi ve numarasi."""
    W = A["altigen"]["genislik_m"]
    sat = 1.5 * W / np.sqrt(3)
    aday = []  # merkezi en yakin altigen = icinde oldugu altigen
    for kay in (0, 1):
        r = np.round((m_xy[:, 1] - kay * sat) / (2 * sat)) * 2 + kay
        q = np.round((m_xy[:, 0] - kay * W / 2) / W)
        aday.append(np.stack([q * W + kay * W / 2, r * sat, q, r], axis=1))
    uz = [np.hypot(*(m_xy - a[:, :2]).T) for a in aday]
    return np.where((uz[0] <= uz[1])[:, None], aday[0], aday[1])


def ortanca(t):
    """Ulasamayan (sonsuz) binalar da sirada sayilir; yarisindan fazlasi ulasamiyorsa None."""
    t = np.sort(t)
    if len(t) == 0 or np.isinf(t).sum() * 2 > len(t):
        return None
    m = float(np.median(t))
    return m if np.isfinite(m) else float(t[len(t) // 2 - 1])  # tam yarisi ulasamiyor


def katman_yaz(ad, tur, alanlar, satirlar):
    """sonuclar.gpkg icindeki yalniz bu katmani yeniler. satirlar: (geometri, degerler)"""
    yol = KOK / A["dosya"]["sonuc"]
    ds = ogr.Open(str(yol), 1) if yol.exists() else ogr.GetDriverByName("GPKG").CreateDataSource(str(yol))
    ly = ds.CreateLayer(ad, HEDEF if tur != ogr.wkbNone else None, tur, ["OVERWRITE=YES"])
    for a, tip in alanlar:
        ly.CreateField(ogr.FieldDefn(a, tip))
    ds.StartTransaction()
    for g, d in satirlar:
        f = ogr.Feature(ly.GetLayerDefn())
        for (a, _), x in zip(alanlar, d):
            if x is not None:
                f[a] = x
        if g is not None:
            f.SetGeometry(ogr.CreateGeometryFromWkb(shapely.to_wkb(g)))
        ly.CreateFeature(f)
    ds.CommitTransaction()


def altigen_yaz(ad, m_xy, dk, gruplar=None):
    """dk: nan = yola baglanamadi, inf = ulasamiyor. gruplar: ek sayi sutunlari {ad: maske}.
    En az bina sayisinin altindaki altigenler hic yazilmaz. (yazilan, gizlenen) doner."""
    gruplar = gruplar or {}
    hx, grup = altigen_no(m_xy), collections.defaultdict(list)
    for i, h in enumerate(hx):
        grup[(h[3], h[2])].append(i)
    R, aci = A["altigen"]["genislik_m"] / np.sqrt(3), np.radians(np.arange(6) * 60 + 30)
    satir, gizli = [], 0
    for _, ii in sorted(grup.items()):
        if len(ii) < A["altigen"]["en_az_bina"]:
            gizli += 1
            continue
        cx, cy = hx[ii[0], :2]
        t = dk[ii][~np.isnan(dk[ii])]
        o = ortanca(t)
        satir.append((shapely.Polygon(np.stack([cx + R * np.cos(aci), cy + R * np.sin(aci)], axis=1)),
                      [len(ii), len(ii) - len(t), *(int(m[ii].sum()) for m in gruplar.values()),
                       None if o is None else round(o, 2)]))
    katman_yaz(ad, ogr.wkbPolygon, [("bina_sayisi", ogr.OFTInteger), ("baglanamayan", ogr.OFTInteger),
                                    *((g, ogr.OFTInteger) for g in gruplar), ("ortanca_dk", ogr.OFTReal)], satir)
    return len(satir), gizli
