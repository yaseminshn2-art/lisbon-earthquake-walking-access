"""Senaryo katmanlarini projeye ekler, 03 ve 04 haritalarini yapar. QGIS kapaliyken calistirin.

Calistirma: python-qgis-ltr.bat kod/4_senaryo_haritalari.py   (once 3_senaryolar.py ve 2_harita.py)
Ingilizce resimler: sonuna --en ekleyin; o zaman lizbon.qgz degismez.
"""
from qgis.core import QgsLineSymbol, QgsMarkerSymbol, QgsSingleSymbolRenderer

from harita_ortak import (A, D, EN, GIZLI, H, UYARI, Sayfa, altlik, bitir, bul, c, ekle, kaydet, kurallar,
                          sonuc_katmani, sure_renkleri)

NORMAL = "Normal gün: ortanca yürüme süresi"
ORTA = next(s for s in A["senaryo"] if s["ad"] == "orta")
INGILIZCE = {"hafif": "Mild", "orta": "Medium", "agir": "Severe"}
HIZ = str(A["yurume"]["hiz_m_sn"])
HIZ = c(HIZ.replace(".", ","), HIZ)
KAYNAK = c("Kaynak: ", "Source: ") + H["kaynak"]
if EN:
    normal = sonuc_katmani(D["sonuc_katman"], "Normal day")
    sure_renkleri(normal)
else:
    normal = bul(NORMAL)
altigen, ust = [normal], NORMAL
for sn in A["senaryo"]:
    l = sonuc_katmani(f"senaryo_{sn['ad']}_altigen",
                      f"{sn['baslik']} senaryo ({sn['dar_m']} m'den dar kapalı): ortanca süre")
    sure_renkleri(l, hepsi=True)
    if not EN:
        ekle(l, ust, acik=False)  # ust uste binmesin diye projede kapali gelir
    altigen.append(l)
    ust = l.name()


def cizgi(renk, en):
    return QgsLineSymbol.createSimple({"line_color": renk, "line_width": str(en), "capstyle": "round"})


kapanan = sonuc_katmani("sokak_genisligi", "Orta senaryoda kapanan sokaklar")
kurallar(kapanan, [
    (cizgi("#d55e00", 0.7), c(f"{ORTA['dar_m']} m'den dar sokak", f"Street narrower than {ORTA['dar_m']} m"), "\"kapali_orta\" = 1 AND \"durum\" <> 'bina alti gecit'"),
    (cizgi("#0072b2", 1.0), c("Bina altı geçidi", "Passage under a building"), "\"kapali_orta\" = 1 AND \"durum\" = 'bina alti gecit'")])
if not EN:
    ekle(kapanan, "Çalışma alanı sınırı", acik=False)
    kaydet()

nokta, cerceve, yollar, bina = (bul(n) for n in
                                ("Toplanma noktaları", "Çalışma alanı sınırı", "Yollar (yürünebilir)", "Binalar"))
zemin = altlik()
ozet = {f["senaryo"]: f for f in sonuc_katmani("senaryo_ozet", "ozet").getFeatures()}
nb = sum(ozet["Orta"][k] for k in ("ulasiyor", "sokagi_kapali", "yolu_kesik", "baglanamayan"))


def yuzde(x):
    y = f"{100 * x / nb:.1f}"
    return c("%" + y.replace(".", ","), y + "%")


# --------------------------------------------------------------- 03: dort harita
kucuk = nokta.clone()
kucuk.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(
    {"name": "circle", "color": "0,150,60", "size": "3", "outline_color": "255,255,255", "outline_width": "0.4"})))
s = Sayfa(420, 184)
s.yazi(c("Dar sokaklar kapanırsa en yakın toplanma noktasına yürüme süresi nasıl değişir?",
         "How does the walking time to the nearest meeting point change if narrow streets close?"), 8, 6, 400, 10, 17, True)
baslik = [("Normal gün", c("Normal gün", "Normal day"))] + [
    (x["baslik"], c(f"{x['baslik']}: {x['dar_m']} m'den dar sokaklar kapalı",
                    f"{INGILIZCE[x['ad']]}: streets under {x['dar_m']} m closed")) for x in A["senaryo"]]
NOKTA, SINIR = c("Toplanma noktaları", "Meeting points"), c("Çalışma alanı sınırı", "Study area")
for i, ((ad, b), l) in enumerate(zip(baslik, altigen)):
    x = 8 + i * 102
    s.yazi(b, x, 19, 98, 7, 12, True)
    s.yazi(c("Ulaşan bina: ", "Buildings that can reach: ") + yuzde(ozet[ad]["ulasiyor"])
           + c("  |  10 dakikada ulaşan: ", "  |  Within 10 minutes: ") + yuzde(ozet[ad]["on_dk_icinde"]),
           x, 25, 98, 6, 9)
    m = s.harita([kucuk, cerceve, l, *zemin], x, 31, 98, 83)
GEN = A["altigen"]["genislik_m"]
s.lejant([(nokta, NOKTA), (cerceve, SINIR),
          (altigen[1], c(f"Ortanca yürüme süresi\n({GEN} m'lik altıgen)", f"Median walking time\n({GEN} m hexagons)"))], 6, 116, 3)
s.olcek(m, 312, 116)
s.yazi(c(f"Yürüme hızı {HIZ} m/sn; yokuş hesapta yok. Bina altı geçitleri üç senaryoda da kapalı. Ulaşamayan binalar "
         f"ortancada en uzun süre sayılır. {GIZLI}",
         f"Walking speed {HIZ} m/s; slopes are not included. Passages under buildings are closed in all three scenarios. "
         f"Buildings that cannot reach a point count as the longest times in the median. {GIZLI}"), 210, 132, 200, 12, 9)
s.yazi(UYARI, 210, 146, 200, 10, 9, True)
s.yazi(KAYNAK, 210, 160, 205, 8, 8)
s.resim(c("cikti/03_senaryolar.png", "cikti/03_scenarios_en.png"))

# ------------------------------------------------------ 04: kapanan sokaklar
s = Sayfa()
s.yazi(c(f"Orta senaryo: kapalı sayılan sokaklar ({ORTA['dar_m']} m'den dar)",
         f"Medium scenario: streets assumed closed (narrower than {ORTA['dar_m']} m)"), 8, 7, 280, 10, 16, True)
m = s.harita([nokta, cerceve, kapanan, bina, *zemin], 8, 20, 208, 174)
s.lejant([(nokta, NOKTA), (cerceve, SINIR), (kapanan, c("Kapalı sayılan yollar", "Assumed closed")),
          (bina, c("Binalar", "Buildings"))], 219, 20)
s.olcek(m, 221, 84)
PARCA, KM = ozet["Orta"]["kapali_parca"], f"{ozet['Orta']['kapali_km']:.1f}"
s.yazi(c(f"Çalışma alanında {PARCA} yol parçası, toplam {KM.replace('.', ',')} km.",
         f"{PARCA} street sections in the study area, {KM} km in total."), 222, 102, 68, 12, 9)
s.yazi(c("Genişlik, karşılıklı iki bina arasındaki mesafedir. Bu bir varsayımdır: haritadaki sokakların depremde "
         "gerçekten kapanacağı anlamına gelmez.",
         "Width is the distance between two facing buildings. This is an assumption: it does not mean that these "
         "streets will really close in an earthquake."), 222, 118, 68, 26, 9)
s.yazi(UYARI, 222, 150, 68, 26, 9, True)
s.yazi(KAYNAK, 8, 197, 280, 8, 8)
s.resim(c("cikti/04_kapanan_sokaklar.png", "cikti/04_closed_streets_en.png"))
bitir()