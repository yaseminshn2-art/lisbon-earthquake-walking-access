# Data sources

Project: **Can You Still Get There? Walking to Safety After an Earthquake in Lisbon**

Rule: data without a confirmed licence is not published on GitHub.

## Data used

| Data | Used for | Source | Licence | Download date | Status |
|---|---|---|---|---|---|
| Streets and walking paths | Walking times | OpenStreetMap, https://www.openstreetmap.org/copyright | ODbL | 2026-12-23 | Used (`veri/lizbon.gpkg`) |
| Building outlines | Street widths and starting points | OpenStreetMap | ODbL | 2026-12-23 | Used (`veri/lizbon.gpkg`) |
| Emergency meeting points (86 according to the city, 86 in the downloaded file) | Destinations | Lisbon City Council open data portal, https://dados.cm-lisboa.pt/en/dataset/plano-municipal-de-emergencia-em-protecao-civil-pmepc/resource/1df28fd3-9c10-4cde-9954-5397e275e333 | Creative Commons CCZero (CC0), checked by the project author on the portal page on 2026-12-23 (page last updated on 18 November) | 2026-12-23 | Used (`veri/lizbon.gpkg`). Only the number, name and parish of each point were kept. Notes, contacts and photo links were removed. |
| Grey background of all maps | Orientation | Drawn by this project from the OpenStreetMap data above. No map server was used. | ODbL (data) | 2026-12-23 | Used in `cikti` and `docs/img` |
| Parish (freguesia) boundaries | Planned: results by parish | - | - | - | Not used and not included |

## Source text on the maps

- © OpenStreetMap contributors (ODbL), openstreetmap.org/copyright
- Emergency meeting points: Câmara Municipal de Lisboa, open data portal (CC0)

## Warning on the maps

> This map is a scenario study. It is not an official evacuation or risk map.
> In an emergency, follow official instructions.

## Related work

| Work | Link | Where was it used? |
|---|---|---|
| "Vulnerabilidades das acessibilidades hospitalares face ao risco sísmico: Acessibilidades ao Centro Hospitalar de Lisboa Central" (master's thesis, 2013) | https://comum.rcaap.pt/handle/10400.26/8962 | Related reading. Not used in the calculations; no text, figure or data was copied |

## Checklist before publishing

- [x] The licence of every data set was read and written in the table
- [x] Source texts are visible on the maps and on the project page
- [x] The scenario warning is visible on the maps that show results
- [x] No city logo and no official look
- [x] No personal data (names, home addresses, property owners)
- [x] Results are for hexagons and streets, not for single buildings
- [x] No passwords or API keys
- [x] Related work is cited (related reading only; no text, data or figure was taken from it)
