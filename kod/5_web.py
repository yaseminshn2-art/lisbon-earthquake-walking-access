"""Web haritasinin verisini (docs/data.js) ve gri arka plan resimlerini (docs/img) uretir.

Calistirma: python-qgis-ltr.bat kod/5_web.py   (once 1, 2, 3 ve 4)
Projeyi ve sonuc dosyasini yalniz okur. Tek tek bina verisi yazmaz, yalniz altigenler.
"""
import json
import math
import re

import shapely
from osgeo import ogr, osr
from qgis.core import QgsCoordinateReferenceSystem, QgsMapRendererParallelJob, QgsMapSettings, QgsRectangle
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor

from harita_ortak import A, D, H, KOK, ZEMIN_RENGI, altlik, bitir, p

ogr.UseExceptions()
osr.UseExceptions()
INGILIZCE = {"hafif": "Mild", "orta": "Medium", "agir": "Severe"}
WEB = KOK / "docs"


def srs(epsg):
    s = osr.SpatialReference()
    s.ImportFromEPSG(epsg)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return s


yerel = srs(A["sehir"]["epsg"])
derece = osr.CoordinateTransformation(yerel, srs(4326))


def latlon(koord):
    return [[round(q[1], 6), round(q[0], 6)] for q in derece.TransformPoints([list(k[:2]) for k in koord])]


def oku(dosya, katman):
    ds = ogr.Open(str(KOK / dosya))
    ly = ds.GetLayerByName(katman)
    alan = [ly.GetLayerDefn().GetFieldDefn(i).GetName() for i in range(ly.GetLayerDefn().GetFieldCount())]
    cik = []
    for f in ly:
        g = f.GetGeometryRef()
        cik.append(({a: f[a] for a in alan}, None if g is None else shapely.from_wkb(bytes(g.ExportToWkb()))))
    return cik


# ---------------------------------------------------------------- senaryolar
ozet = [o for o, _ in oku(D["sonuc"], "senaryo_ozet")]
toplam = sum(ozet[0][k] for k in ("ulasiyor", "sokagi_kapali", "yolu_kesik", "baglanamayan"))
senaryo = []
for i, o in enumerate(ozet):
    ad = "Normal day" if i == 0 else INGILIZCE[A["senaryo"][i - 1]["ad"]]
    senaryo.append({"name": ad, "limit": o["dar_m"], "reach": o["ulasiyor"], "ten": o["on_dk_icinde"],
                    "streets": o["kapali_parca"]})

# altigenler: ayni altigen dort katmanda da ayni yerde
katmanlar = [oku(D["sonuc"], D["sonuc_katman"])] + [oku(D["sonuc"], f"senaryo_{s['ad']}_altigen") for s in A["senaryo"]]
altigen = []
for dortlu in zip(*katmanlar, strict=True):
    g = dortlu[0][1]
    assert all(x[1].equals(g) for x in dortlu), "altigenler ayni sirada degil"
    n, bag = dortlu[0][0]["bina_sayisi"], dortlu[0][0]["baglanamayan"]
    assert n >= A["altigen"]["en_az_bina"]
    s = [[n - bag, 0, 0, dortlu[0][0]["ortanca_dk"]]]  # [ulasan, sokagi kapali, yolu kesik, ortanca dk]
    for x, _ in dortlu[1:]:
        assert x["ulasiyor"] + x["sokagi_kapali"] + x["yolu_kesik"] + bag == n
        s.append([x["ulasiyor"], x["sokagi_kapali"], x["yolu_kesik"], x["ortanca_dk"]])
    altigen.append({"n": n, "u": bag, "s": s, "g": latlon(shapely.get_coordinates(g)[:6])})

# kapanan sokaklar: hangi senaryodan baslayarak kapali, bina alti gecit mi
alan = oku(D["veri"], "calisma_alani")
calisma = next(g for a, g in alan if a["aciklama"] == "Calisma alani")
cevre = max((g for _, g in alan), key=lambda g: g.area)
sokak = []
for a, g in oku(D["sonuc"], "sokak_genisligi"):
    ilk = next((i + 1 for i, s in enumerate(A["senaryo"]) if a[f"kapali_{s['ad']}"]), None)
    if ilk and g.intersects(calisma):
        sokak.append({"from": ilk, "p": int(a["durum"] == "bina alti gecit"), "g": latlon(g.coords)})
for i in range(1, len(senaryo)):
    assert sum(x["from"] <= i for x in sokak) == senaryo[i]["streets"], "kapali sokak sayisi tutmuyor"

nokta = []
for a, g in oku(D["veri"], "toplanma_noktalari"):
    if cevre.covers(g):  # hesapta kullanilan noktalar
        ad = re.sub(r"\s+", " ", a["NOME"] or a["DESIGNACAO"]).strip()
        nokta.append({"name": ad, "short": re.split(r" - | \(", ad)[0], "in": int(calisma.covers(g)),
                      "g": latlon(g.coords)[0]})

# ------------- gri arka plan (kendi verimizden cizilir, harita sunucusu kullanilmaz)
x0, y0, x1, y1 = calisma.buffer(1000).bounds
kose = osr.CoordinateTransformation(yerel, srs(3857)).TransformPoints([[x0, y0], [x0, y1], [x1, y0], [x1, y1]])
kx, ky = [k[0] for k in kose], [k[1] for k in kose]
katman = altlik()
resim = []
for z in (15, 16):
    c = 2 * math.pi * 6378137 / 256 / 2 ** z  # bir pikselin boyu
    w, h = int((max(kx) - min(kx)) / c), int((max(ky) - min(ky)) / c)
    k = QgsRectangle(min(kx), min(ky), min(kx) + w * c, min(ky) + h * c)
    m = QgsMapSettings()
    m.setLayers(katman)
    m.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    m.setTransformContext(p.transformContext())
    m.setOutputDpi(96)
    m.setOutputSize(QSize(w, h))
    m.setExtent(k)
    m.setBackgroundColor(QColor(ZEMIN_RENGI))
    j = QgsMapRendererParallelJob(m)
    j.start()
    j.waitForFinished()
    assert not j.errors(), [e.message for e in j.errors()]
    ad = f"img/base_{z}.jpg"
    assert j.renderedImage().save(str(WEB / ad), "JPG", 82)
    ters = osr.CoordinateTransformation(srs(3857), srs(4326))
    a, b = ters.TransformPoint(k.xMinimum(), k.yMinimum()), ters.TransformPoint(k.xMaximum(), k.yMaximum())
    resim.append({"zoom": z, "src": ad, "bounds": [[a[1], a[0]], [b[1], b[0]]]})
    print(ad, w, h)

veri = {"total": toplam, "unconnected": ozet[0]["baglanamayan"], "speed": A["yurume"]["hiz_m_sn"],
        "hexWidth": A["altigen"]["genislik_m"], "minBuildings": A["altigen"]["en_az_bina"],
        "breaks": H["sinirlar_dk"], "colors": H["renkler"], "scenarios": senaryo, "base": resim,
        "area": latlon(shapely.get_coordinates(calisma)), "points": nokta, "streets": sokak, "hexes": altigen}
(WEB / "data.js").write_text("// Made by kod/5_web.py. Do not edit by hand.\n// Contains data from OpenStreetMap "
                             "contributors, https://www.openstreetmap.org/copyright\n// Licence of this file: ODbL 1.0, "
                             "https://opendatacommons.org/licenses/odbl/1-0/\n// Meeting points: Camara Municipal de "
                             "Lisboa (CC0).\nwindow.MAP_DATA = "
                             + json.dumps(veri, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + ";\n",
                             encoding="utf-8", newline="\n")
print(len(altigen), "altigen,", len(sokak), "sokak parcasi,", len(nokta), "nokta")
bitir()