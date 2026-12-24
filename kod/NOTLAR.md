# Calculation notes: normal day and earthquake scenarios

Calculated on 2026-12-23. Settings: `ayarlar.toml`.
File names, settings and code comments are in Turkish. The table below explains the names.

| Turkish name | Meaning |
|---|---|
| `kod`, `veri`, `cikti`, `ham` | code, data, output, raw |
| `hafif`, `orta`, `agir` | mild, medium, severe |
| `ayarlar.toml`, `ortak.py` | settings, shared code |

## Order of the steps (with QGIS closed)

1. `1_yurume_suresi.py`: calculates the walking times and writes them to `veri/sonuclar.gpkg`.
2. `2_harita.py`: adds the layer to the `lizbon.qgz` project and makes the PNG map.
3. `3_senaryolar.py`: measures street widths and calculates the three scenarios.
4. `4_senaryo_haritalari.py`: adds the scenario layers to the project and makes maps 03 and 04.
   With `--en` it makes the English versions and does not change the project.
5. `5_web.py`: makes the data and the background images of the web map in `docs/`.

`ortak.py` and `harita_ortak.py` are shared parts. They are not run on their own.
All steps use the Python that comes with QGIS (`python-qgis-ltr.bat`).

Steps 1 and 3 also read the raw street file `veri/ham/osm/yollar_ham.json`. It is not in the published files.

For another city, change `ayarlar.toml` and prepare the data of that city with the same layer names.
`2_harita.py` looks for the layer names that are already in the project.

## Limitations

- **Slopes are not included.** Lisbon is very hilly, so real times can be longer.
- Stairs are also calculated at 1.2 m/s, like flat streets.
- Traffic lights, crowds and different walking speeds are not included.
- Each meeting area is one point. Reaching the edge of the area may take less time.

## Assumptions

- Streets join only at a shared OSM node. Bridges and tunnels that cross on the map are not connected.
- A building is connected from its centre to the nearest street by a straight line. It is not connected to bridges, tunnels or indoor paths.
- A building more than 50 metres from a street counts as "not connected".
- People walk straight across squares, but not through gaps drawn inside the square in OSM.
- Customer-only paths (unless OSM also gives permission to walk) and road tunnels were removed.
- "Building" means every structure in OSM. Small structures such as sheds and canopies are included.

# Earthquake scenarios

**This is a "what if" study.** It does not predict which street will really close.
Closing depends only on street width. Building height, type and age, and the strength of the earthquake are not included.

## How was street width measured?

- Street section: the street between two junctions (or the edge of a square).
- Every 10 metres we looked up to 30 metres to each side, at a right angle to the street. Width = the distance between the first buildings on the two sides.
- The width of a section is the median of the measurements that have a building on both sides.
- If more than half of the measurements do not have two facing buildings, the section is "open area" or "building on one side" and does not close.
- Not counted as walls: canopies, pillars, kiosks, sheds, greenhouses, storage tanks and underground structures.
- Bridges, tunnels, streets on another level and the inside of squares do not close.
- Passages under buildings (OSM `tunnel=building_passage`) are closed in all three scenarios.
- Streets that pass through a building outline in OSM but are not marked as a passage could not be measured. They stay open.

| Sections in the study area | Number |
|---|---|
| Width measured | 3,290 |
| Open area | 2,190 |
| Building on one side only | 1,845 |
| Inside a square | 1,708 |
| Bridge, tunnel or another level | 329 |
| Passage under a building | 76 |
| Overlaps a building outline, not measurable | 43 |

## Scenario rules

- Closed: streets narrower than 4 m in Mild, 6 m in Medium and 8 m in Severe (`ayarlar.toml`).
- Nobody can pass through a closed section.
- Each building stays connected to its normal-day street. If that street is closed, the building counts as "own street closed".
- All percentages use all 9,805 buildings (the 14 buildings that are not connected to a street are shown separately).
- In a hexagon, buildings that cannot reach a point count as the longest times in the median. If more than half cannot reach a point, the hexagon is black.
- 63 hexagons with fewer than 3 buildings were removed from all maps and from the results file.

## Results (2026-12-23)

| | Normal | Mild | Medium | Severe |
|---|---|---|---|---|
| Can reach a point | 99.9% | 84.5% | 66.6% | 52.5% |
| Own street closed | - | 12.5% | 28.1% | 40.4% |
| Street open, route cut | - | 2.9% | 5.1% | 6.9% |
| Not connected to a street | 0.1% | 0.1% | 0.1% | 0.1% |
| Reach a point within 10 minutes (of all buildings) | 81.1% | 67.4% | 48.8% | 34.6% |
| Median extra time, buildings that reach a point | - | 0.0 min | 0.0 min | 0.0 min |
| Mean extra time, buildings that reach a point | - | 0.1 min | 0.5 min | 1.0 min |
| More than 1 minute longer, of those that reach a point | - | 5.0% | 16.3% | 26.7% |

## Points to note

- **Extra time alone is misleading:** buildings that cannot reach a point are not in that figure. The main effect is the share of buildings that cannot reach a point.
- **The median can hide a narrow spot.** Example: in Alto do Longo the median is 4.6 m but the narrowest measurement is 1.9 m.
- **Streets close to a limit are uncertain.** Travessa do Marquês de Sampaio measured 6.4 m, but a second method gave 5.5 m.
  In the Medium scenario, whether it is open or closed depends on the method.
- The "own street" of 1,081 buildings connected to the edge of a square never closes.
- Comparison with OSM: for 90 street sections with a width in OSM, our measurement is wider by a median of 3.5 m. This is expected,
  because OSM often gives only the width of the road for cars. It does not prove that the measurement is correct.
