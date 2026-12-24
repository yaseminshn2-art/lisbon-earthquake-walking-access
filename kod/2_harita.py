"""Normal gun altigenlerini projeye ekler ve PNG haritayi yapar. QGIS kapaliyken calistirin.

Calistirma: python-qgis-ltr.bat kod/2_harita.py   (once 1_yurume_suresi.py)
"""
from harita_ortak import (A, D, GIZLI, H, UYARI, Sayfa, altlik, bitir, bul, ekle, kaydet, sonuc_katmani,
                          sure_renkleri)

alt = sonuc_katmani(D["sonuc_katman"], "Normal gün: ortanca yürüme süresi")
sure_renkleri(alt)
ekle(alt, "Çalışma alanı sınırı")
kaydet()

nokta, cerceve, yollar = (bul(n) for n in ("Toplanma noktaları", "Çalışma alanı sınırı", "Yollar (yürünebilir)"))
zemin = altlik()
s = Sayfa()
s.yazi(H["baslik"], 8, 7, 280, 10, 16, True)
m = s.harita([nokta, cerceve, yollar, alt, *zemin], 8, 20, 208, 174)
s.lejant([(nokta, "Toplanma noktaları"), (cerceve, "Çalışma alanı sınırı"), (yollar, "Yollar (yürünebilir)"),
          (alt, f"Ortanca yürüme süresi\n({A['altigen']['genislik_m']} m'lik altıgen)")], 219, 20)
s.olcek(m, 221, 118)
s.yazi(f"Yürüme hızı: {str(A['yurume']['hiz_m_sn']).replace('.', ',')} m/sn. Yokuş ve merdiven yavaşlığı hesaba "
       f"katılmadı; gerçek süre daha uzun olabilir. {GIZLI}", 222, 134, 68, 26, 9)
s.yazi(UYARI, 222, 164, 68, 26, 9, True)
s.yazi("Kaynak: " + H["kaynak"], 8, 197, 280, 8, 8)
s.resim(D["harita"])
bitir()