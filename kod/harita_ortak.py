"""Harita kodlarinin ortak parcalari: proje acma, renkler, sayfa duzeni."""
import os
import pathlib
import re
import sys
import tomllib
import zipfile

from qgis.core import (Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFillSymbol, QgsLineSymbol,
                       QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap,
                       QgsLayoutItemScaleBar, QgsLayoutPoint, QgsLayoutSize, QgsLegendStyle, QgsPrintLayout,
                       QgsProject, QgsRuleBasedRenderer, QgsSingleSymbolRenderer, QgsTextFormat, QgsVectorLayer)
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtGui import QColor, QFont

KOK = pathlib.Path(__file__).resolve().parent.parent
A = tomllib.loads((KOK / "kod/ayarlar.toml").read_text(encoding="utf-8"))
H, D = A["harita"], A["dosya"]
EN = "--en" in sys.argv  # Ingilizce harita: yalniz resim yapar, projeyi kaydetmez


def c(tr, en):
    return en if EN else tr


UYARI = c("Bu harita bir senaryo çalışmasıdır. Resmî tahliye veya risk haritası değildir. "
          "Acil durumda yetkililerin talimatlarına uyun.",
          "This map is a scenario study. It is not an official evacuation or risk map. "
          "In an emergency, follow official instructions.")
GIZLI = c(f"{A['altigen']['en_az_bina']}'ten az binası olan altıgenler gösterilmez.",
          f"Hexagons with fewer than {A['altigen']['en_az_bina']} buildings are not shown.")

app = QgsApplication([], True)
app.initQgis()
p = QgsProject.instance()
tuval = QgsMapCanvas()  # kayitli harita gorunumunu korumak icin
tuval.setObjectName("theMapCanvas")
tuval.resize(1200, 900)
assert p.read(str(KOK / D["proje"])), "proje acilamadi"
agac = p.layerTreeRoot()


def bul(ad):
    return p.mapLayersByName(ad)[0]


def sonuc_katmani(tablo, ad):
    l = QgsVectorLayer(f"{(KOK / D['sonuc']).as_posix()}|layername={tablo}", ad, "ogr")
    assert l.isValid(), f"{tablo} acilamadi"
    return l


def ekle(l, ustundeki, acik=True):
    """Katmani, adi verilen katmanin hemen altina koyar; ayni adli eskisini degistirir."""
    for eski in p.mapLayersByName(l.name()):
        p.removeMapLayer(eski)
    p.addMapLayer(l, False)
    sira = [x.name() for x in agac.findLayers()].index(ustundeki) + 1
    agac.insertLayer(sira, l).setItemVisibilityChecked(acik)


def kisisel_sil(dosya):
    """QGIS'in proje dosyasina yazdigi kullanici adini siler."""
    gecici = dosya.with_suffix(".tmp")
    with zipfile.ZipFile(dosya) as eski, zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED) as yeni:
        for i in eski.infolist():
            v = eski.read(i)
            if i.filename.endswith(".qgs"):
                v = re.sub(rb'(saveUser(?:Full)?)="[^"]*"', rb'\1=""', v)
                v = re.sub(rb"<author>[^<]*</author>", b"<author></author>", v)
            yeni.writestr(i, v)
    os.replace(gecici, dosya)


def kaydet():
    assert not EN, "Ingilizce harita projeyi kaydetmez"
    p.setFilePathStorage(Qgis.FilePathType.Relative)
    assert p.write(), p.error()
    kisisel_sil(KOK / D["proje"])
    print("proje kaydedildi:", [x.name() for x in agac.findLayers()])


def kurallar(l, liste):
    """liste: (simge, etiket, ifade)"""
    kok = QgsRuleBasedRenderer.Rule(None)
    for simge, etiket, ifade in liste:
        kok.appendChild(QgsRuleBasedRenderer.Rule(simge, 0, 0, ifade, etiket))
    l.setRenderer(QgsRuleBasedRenderer(kok))


def sure_renkleri(l, hepsi=False):
    """Butun sure haritalarinda ayni renkler. hepsi: bos siniflari da lejantta goster."""
    def simge(renk):
        s = QgsFillSymbol.createSimple({"color": renk, "outline_color": "120,120,120", "outline_width": "0.08"})
        s.setOpacity(0.85)
        return s

    sinir = [0, *H["sinirlar_dk"]]
    k = []
    for i, renk in enumerate(H["renkler"]):
        if i + 1 < len(sinir):
            k.append((simge(renk), f"{sinir[i]}-{sinir[i + 1]} " + c("dakika", "minutes"),
                      f'"ortanca_dk" {">=" if i == 0 else ">"} {sinir[i]} AND "ortanca_dk" <= {sinir[i + 1]}'))
        else:
            k.append((simge(renk), c(f"{sinir[i]} dakikadan fazla", f"Over {sinir[i]} minutes"), f'"ortanca_dk" > {sinir[i]}'))
    for renk, etiket, ifade in (
            ("#000000", c("Binaların yarısından fazlası ulaşamıyor", "More than half of buildings cannot reach a point"),
             '"ortanca_dk" IS NULL AND "bina_sayisi" > "baglanamayan"'),
            ("#b0b0b0", c("Hesaplanamadı (yola bağlanamadı)", "No result (not connected to a street)"),
             '"ortanca_dk" IS NULL AND "bina_sayisi" = "baglanamayan"')):
        l.setSubsetString("")
        if any(True for _ in l.getFeatures(ifade)) or (hepsi and renk == "#000000"):
            k.append((simge(renk), etiket, ifade))
    kurallar(l, k)


ZEMIN_RENGI = "#e9e9e9"


def altlik():
    """Gri arka plan. Kendi verimizden cizilir, harita sunucusu kullanilmaz. Ustteki katman once."""
    def cizim(tablo, simge, kosul=""):
        l = QgsVectorLayer(f"{(KOK / D['veri']).as_posix()}|layername={tablo}" + (f"|subset={kosul}" if kosul else ""),
                           tablo, "ogr")
        assert l.isValid(), tablo
        l.setRenderer(QgsSingleSymbolRenderer(simge))
        return l

    def dolgu(renk):
        return QgsFillSymbol.createSimple({"color": renk, "outline_style": "no"})

    def yol(metre):
        return QgsLineSymbol.createSimple({"line_color": "#ffffff", "line_width": str(metre), "capstyle": "round",
                                           "line_width_unit": "RenderMetersInMapUnits", "joinstyle": "round"})

    ana = "('trunk','trunk_link','primary','primary_link','secondary','secondary_link','tertiary')"
    ince = "('footway','path','steps','cycleway','track')"
    return [cizim("binalar", dolgu("#cfcfcf")),
            cizim("yurunebilir_yollar", yol(11), f'"highway" IN {ana}'),
            cizim("yurunebilir_yollar", yol(6), f'"highway" NOT IN {ana} AND "highway" NOT IN {ince}'),
            cizim("yurunebilir_yollar", yol(2.6), f'"highway" IN {ince}'),
            cizim("yurunebilir_alanlar", dolgu("#ffffff"))]


def bicim(boy, kalin=False):
    f = QgsTextFormat()
    f.setFont(QFont("Arial", weight=QFont.Bold if kalin else QFont.Normal))
    f.setSize(boy)
    f.setColor(QColor("#222222"))
    return f


class Sayfa:
    def __init__(self, en=297, boy=210):
        self.kopya = []
        self.y = QgsPrintLayout(p)
        self.y.initializeDefaults()
        self.y.pageCollection().page(0).setPageSize(QgsLayoutSize(en, boy))

    def koy(self, oge, x, y, w, h):
        self.y.addLayoutItem(oge)
        oge.attemptMove(QgsLayoutPoint(x, y))
        oge.attemptResize(QgsLayoutSize(w, h))

    def yazi(self, metin, x, y, w, h, boy, kalin=False):
        e = QgsLayoutItemLabel(self.y)
        e.setText(metin)
        e.setTextFormat(bicim(boy, kalin))
        self.koy(e, x, y, w, h)

    def harita(self, katmanlar, x, y, w, h):
        m = QgsLayoutItemMap(self.y)
        self.koy(m, x, y, w, h)
        crs = QgsCoordinateReferenceSystem.fromEpsgId(A["sehir"]["epsg"])
        m.setCrs(crs)
        m.setLayers(katmanlar)
        m.setKeepLayerSet(True)
        sinir = bul("Çalışma alanı sınırı")
        k = QgsCoordinateTransform(sinir.crs(), crs, p).transformBoundingBox(sinir.extent())
        k.scale(1.06)
        m.zoomToExtent(k)
        m.setFrameEnabled(True)
        m.setBackgroundColor(QColor(ZEMIN_RENGI))
        return m

    def lejant(self, katmanlar, x, y, sutun=1, bol=False):
        lj = QgsLayoutItemLegend(self.y)
        lj.setAutoUpdateModel(False)
        kok = lj.model().rootGroup()
        kok.clear()
        for l, ad in katmanlar:
            if EN:  # tek simgeli katmanda lejant, projedeki Turkce adi yazar
                l = l.clone()
                l.setName(ad)
                self.kopya.append(l)
            d = kok.addLayer(l)
            d.setCustomProperty("cached_name", ad)
            d.setCustomProperty("legend/title-label", ad)
        lj.setWrapString("\n")
        lj.setColumnCount(sutun)
        lj.setSplitLayer(bol)
        for st, boy, kal in ((QgsLegendStyle.Title, 12, True), (QgsLegendStyle.Subgroup, 10, True),
                             (QgsLegendStyle.SymbolLabel, 10, False)):
            b = lj.style(st)
            b.setTextFormat(bicim(boy, kal))
            lj.setStyle(st, b)
        lj.setTitle(c("Lejant", "Legend"))
        self.koy(lj, x, y, 72, 40)

    def olcek(self, m, x, y):
        o = QgsLayoutItemScaleBar(self.y)
        o.setLinkedMap(m)
        o.setStyle("Single Box")
        o.setUnits(Qgis.DistanceUnit.Meters)
        o.setUnitLabel("m")
        o.setNumberOfSegments(2)
        o.setNumberOfSegmentsLeft(0)
        o.setUnitsPerSegment(250)
        o.setTextFormat(bicim(9))
        self.koy(o, x, y, 60, 14)

    def resim(self, dosya):
        ust = p.metadata()  # QGIS kaydederken yazar adini ekler; resme gecmesin
        ust.setAuthor("")
        p.setMetadata(ust)
        a = QgsLayoutExporter.ImageExportSettings()
        a.dpi = 200
        s = QgsLayoutExporter(self.y).exportToImage(str(KOK / dosya), a)
        assert s == QgsLayoutExporter.Success, f"{dosya} yazilamadi: {s}"
        print("harita:", dosya)


def bitir():
    sys.stdout.flush()
    os._exit(0)