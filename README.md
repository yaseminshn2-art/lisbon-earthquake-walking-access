# Can You Still Get There?

**Walking to safety after an earthquake in Lisbon**

[![Web map, Medium scenario: colours show the median walking time to the nearest meeting point](cikti/06_web_masaustu.png)](https://yaseminshn2-art.github.io/lisbon-earthquake-walking-access/)

**Live map:** https://yaseminshn2-art.github.io/lisbon-earthquake-walking-access/

> **Scenario study. Not an official evacuation or risk map. In an emergency, follow official instructions.**

## The question

The city of Lisbon publishes a list of emergency meeting points. This project explores one question:
if some narrow streets in the historic centre were not available after an earthquake, how would the walk to the nearest meeting point change?

The aim is to show, with open data, how street width and walking access are connected.

## Main finding

**In this model, access depends on open streets as well as on short distances.** On a normal day, almost every building in the model has a walking route to a meeting point, and most routes take less than 10 minutes.
When streets narrower than 6 m are treated as closed (Medium scenario), two out of three buildings still have a route. For the others, the main reason is that their own street is one of the closed ones.

These numbers compare scenarios. They are not a forecast.

| Scenario | Closed streets | Buildings that can reach a meeting point | Within 10 minutes |
|---|---|---|---|
| Normal day | none | 99.9% | 81.1% |
| Mild | narrower than 4 m | 84.5% | 67.4% |
| Medium | narrower than 6 m | 66.6% | 48.8% |
| Severe | narrower than 8 m | 52.5% | 34.6% |

Both percentages use all 9,805 buildings in the study area. Passages under buildings are closed in all three scenarios.

![Four maps: normal day, Mild, Medium and Severe](cikti/03_scenarios_en.png)

## Method

1. Build a walking network from OpenStreetMap streets, paths and squares.
2. Find the shortest walk from each building to the nearest meeting point, at 1.2 m/s.
3. Measure street width every 10 m, as the distance between facing buildings.
4. Close the narrow streets of each scenario and calculate the walks again.
5. Show the median time in hexagons that are 100 m wide.

More detail: [kod/NOTLAR.md](kod/NOTLAR.md) (calculation notes, in English).

## Assumptions

- Streets close by one simple rule: their width. Passages under buildings are also closed. A closed street is not used at all.
- The limits of 4, 6 and 8 m were chosen for this study to compare three levels. They are not official values.
- Each building uses its nearest street. If that street is closed, the building has no route in the model.
- Bridges, tunnels, open areas and the inside of squares stay open.
- Meeting points up to 1 km outside the study area are also used.
- "Building" means every structure in OpenStreetMap, also small ones such as sheds.

## Scope and limitations

The model is simple on purpose, so that it is easy to follow. This is what it covers and what it leaves out:

- **Slopes** are not part of this version. Times are for flat walking and stairs count as flat streets, so the "within 10 minutes" values are best read as an upper estimate. Adding slopes is a natural next step.
- **Building height, type, age and strength**, and the strength of the earthquake, are outside the scope.
- **Street widths** come from building outlines in OpenStreetMap. Each section has one typical width, so results for streets close to a limit depend on the method.
- **The capacity** of the meeting points is not part of the study.
- 14 buildings are too far from a mapped street. They are counted as having no route.
- The results have not been peer reviewed. Comments and corrections are welcome.

## Data sources

| Data | Source | Licence |
|---|---|---|
| Streets, squares, buildings, background map | [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | ODbL |
| Emergency meeting points | [Câmara Municipal de Lisboa, open data portal](https://dados.cm-lisboa.pt/en/dataset/plano-municipal-de-emergencia-em-protecao-civil-pmepc/resource/1df28fd3-9c10-4cde-9954-5397e275e333) | CC0 |

The data was downloaded on 2026-12-23. The OpenStreetMap data was cut to the study area, filtered and used to calculate new results. See [DATA_SOURCES.md](DATA_SOURCES.md).

## How to run it

**Only look at the map:** download the project and open `docs/index.html` with a double click. No installation or API key is needed.

**Look at the layers:** open `lizbon.qgz` in QGIS.

**Make the maps again:** you need QGIS 3.44 on Windows. Close QGIS, open PowerShell in the project folder and run:

```powershell
& "C:\Program Files\QGIS 3.44.16\bin\python-qgis-ltr.bat" kod\4_senaryo_haritalari.py --en
```

The other scripts in `kod` run in the same way, in the order 1 to 5. Two things to know:

- Scripts 1 and 3 (the calculations) also need the raw OpenStreetMap street file. It is **not** in this repository, and the script that prepared the data is not included. The results are ready in `veri/sonuclar.gpkg`.
- The scripts do not use a map server. The grey background is drawn from `veri/lizbon.gpkg`. The project `lizbon.qgz` also has an online OpenStreetMap layer. When you use it, follow the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/).

| Folder | Content |
|---|---|
| `docs` | Web map |
| `kod` | Python code and settings (names and comments in Turkish) |
| `veri` | Input data and results (GeoPackage) |
| `cikti` | Map images (files ending in `_en` are in English) |

## Please note

- This is an independent project. It is not connected to or approved by the city of Lisbon, any emergency service, OpenStreetMap or any other organisation named here.
- The scenarios are assumptions. They are not an assessment of any street, building, place or emergency plan.
- Meeting points were downloaded on 2026-12-23 and can change. For current information, use the official channels of the city.
- The project is for learning and discussion. Please do not use it for evacuation, safety, property, building or insurance decisions.
- The maps, data and code are provided as they are, without any guarantee.

## Licences

- **Code:** [MIT](LICENSE).
- **Data from OpenStreetMap: [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/), not MIT.** This covers `veri/lizbon.gpkg`, `veri/sonuclar.gpkg` and `docs/data.js`. See [veri/README.md](veri/README.md). If you share them or a changed version, credit "© OpenStreetMap contributors" and keep the ODbL.
- **Maps and images** made from this data must also show "© OpenStreetMap contributors" and openstreetmap.org/copyright.
- **Meeting points:** CC0.
- **Leaflet** (in `docs/lib/leaflet`): [BSD 2-Clause](docs/lib/leaflet/LICENSE).

Built with the help of [Claude Code](https://claude.com/claude-code).

---

## Türkçe özet

Bu proje açık verilerle şu soruyu inceler: Lizbon'un tarihî merkezinde bir depremden sonra bazı dar sokaklar kullanılamazsa, en yakın toplanma noktasına yürüyüş nasıl değişir?

Modelde normal günde binaların %99,9'unun bir toplanma noktasına yürüme yolu var. 6 metreden dar sokaklar kapalı sayıldığında bu oran %66,6, 8 metreden dar sokaklar kapalı sayıldığında %52,5 oluyor. Modelde ulaşım, mesafenin yanında sokakların açık olmasına da bağlı. Bu sayılar senaryoları karşılaştırır, bir öngörü değildir.

Yokuş, bina yüksekliği ve bina dayanıklılığı bu sürümün kapsamında değildir. **Bu bir senaryo çalışmasıdır; resmî tahliye veya risk haritası değildir. Acil durumda yetkililerin talimatlarına uyun.** Proje bağımsızdır, Lizbon Belediyesi ile bağlantısı yoktur. Güvenlik, mülk veya sigorta kararları için kullanılmamalıdır.
