# Moscow metro schematic — complete reference edition

The editable SVG is complete for the user-supplied `metro_map_ru_v3-2.pdf`:
**309 station markers, 98 unique transfer pairs, 18 line/branch groups.**
All МЦД lines and their transfers are excluded. Scope follows the supplied
reference, rather than a separately verified live service date.

The routes, spacing, typography and legend were composed independently.
No PDF paths, images, logos, font outlines or external resources are embedded.
Every station and route is native SVG geometry/text.

## Files

- `moscow-metro-schema.svg` — editable finished map.
- `moscow-metro-schema-preview.png` — rendered preview.
- `moscow-metro-schema.json` — station positions, line geometry and transfers.
- `../../scripts/build_metro_schema.py` — source of truth; standard library only.
- `../../scripts/metro_geometry.py` — final route and ring refinement.
- `moscow-metro-schema-label-layout.json` — native label anchors for the refined geometry.

Rebuild from the repository root:

```sh
python3 scripts/build_metro_schema.py
```

Regenerate the PNG after changing the SVG. The preview is not embedded in it.

## Coverage

| Group | Line | Stations | Transfer pairs touching this group |
| --- | --- | ---: | ---: |
| 1 | Сокольническая | 27 | 15 |
| 2 | Замоскворецкая | 24 | 13 |
| 3 | Арбатско-Покровская | 22 | 13 |
| 4 | Филёвская | 11 | 8 |
| 4А | Филёвская · ответвление | 2 | 3 |
| 5 | Кольцевая | 12 | 15 |
| 6 | Калужско-Рижская | 24 | 13 |
| 7 | Таганско-Краснопресненская | 23 | 15 |
| 8 | Калининская | 8 | 7 |
| 8А | Солнцевская | 14 | 4 |
| 9 | Серпуховско-Тимирязевская | 25 | 14 |
| 10 | Люблинско-Дмитровская | 26 | 14 |
| 11 | Большая кольцевая | 29 | 22 |
| 12 | Бутовская | 7 | 2 |
| 14 | Московское центральное кольцо | 31 | 26 |
| 15 | Некрасовская | 8 | 3 |
| 16 | Троицкая | 11 | 5 |
| 17 | Рублёво-Архангельская | 5 | 4 |

Each transfer appears in the totals of both participating groups. There are
98 distinct records overall: 25 walking connections and 73 metro connections.
A geometric crossing alone never creates a transfer record.

The Филёвская branch has two distinct stations, Москва-Сити and Деловой центр.
Its outer-to-center order is **Москва-Сити (terminal) → Деловой центр → Киевская**.
It joins the main line at Киевская and shares the central trunk. Its
`shared_route` metadata records that relationship without duplicating stations.
The Москва-Сити terminal now starts directly on the horizontal branch approach,
without a downward spur. The МЦК Москва-Сити marker is moved upward along the
unchanged ring curve to align with it. Line 17 approaches Деловой центр above
this walking connection, keeping the dashed transfer clear; its transfer to
4А and 8А remains in place as a connection between their distinct markers.
The eastern line 8 and western line 8А remain separate.

Line 17 has all five stations: Бульвар Генерала Карбышева, Народное Ополчение,
Звенигородская, Шелепиха and Деловой центр. All four of its transfer pairs
were already present: Народное Ополчение (11), Шелепиха (14), Деловой центр
(4А and 8А). Its former overview placeholder `Москва-Сити (17)` is corrected
to `Шелепиха (17)`. `previous_map_id` records
the correction; it does not represent an official station rename. Москва-Сити
remains the name of the separate МЦК/4А hub nearby.

## Layout and data

The canvas is 2200 × 2910. Кольцевая remains an exact SVG circle with radius
440, increased from 240; its interior has 3.36 times the original area.
The original source coordinates first undergo the continuous central expansion.
A final geometry pass then removes small bends introduced by that expansion.
The straightening pass reduced the open routes to 74 interior vertices from 120,
before adding the northern line 10 curves described below. Near-horizontal,
vertical and 45-degree runs are aligned where that can be done without pulling
interchanges far out of place. Necessary bends remain, including the central
line 3 approach that preserves its position below line 4. The branch still
joins the main line at Киевская.

The northern line 10 approach after Селигерская and its return around
Фонвизинская / Бутырская now use native cubic Bézier curves. Their tangent
directions agree at every northern join, including the return to the straight
trunk at Марьина роща. This northern refinement keeps its transfer anchors
and neighboring lines in place. The rounding
fits within the existing canvas. Stations on the edited curves keep their
ordered route parameters; JSON samples include each marker exactly.

The two central bends around Трубная also use tangent-continuous cubic curves.
Трубная and Цветной бульвар move approximately 54 units right together, keeping
their transfer vector unchanged. A local curved approach on line 9 accommodates
its moved marker; Менделеевская, Чеховская and the other stations stay fixed.
The Сухаревская caption moves slightly upward to leave room for Трубная.

The southern band below МЦК gains 170 vertical units. The former y interval
1755–1840 is stretched threefold, with a constant translation below it.
Routes crossing the band retain their relative order and transfers; МЦК
itself stays fixed. Stations on line 6 are redistributed after Ленинский
проспект, with gaps of at least 45 units. Калужская sits beside Воронцовская,
while Новые Черёмушки stays clearly above БКЛ. Line 9 gains separate rows for
Нагорная and Нахимовский проспект, with local captions on the right. Зюзино's
caption is directly below its marker. The lower routes and legend move down
to accommodate the extra space.

БКЛ and МЦК are native closed cubic Bézier paths. МЦК has 16 segments.
БКЛ's original 16 segments are subdivided exactly into 128 before its southern
control vertices are stretched, keeping the transition smooth and local.
Their position, tangent and curvature are continuous at every join, including
the closing seam. Кольцевая keeps its exact circular arcs. Sampled JSON paths
include all station parameters so markers agree with both the SVG curves and
the exported geometry.

The southeast БКЛ arc is lowered locally beneath Коломенская to bring its
Каширская marker within 22.1 units of Каширская on line 2. A compact vertical
displacement of the periodic spline controls keeps the contour C2 continuous.
The nearby БКЛ stations follow the revised arc in their existing order. Line 2
keeps its geometry; Коломенская's caption sits on the left, clear of БКЛ.
The lower contour around Варшавская is fitted to one broad convex sweep,
removing the wave introduced by the local Каширская displacement. The fit
pins Каховская, Каширская and Кленовый бульвар to their existing positions;
only Варшавская's marker moves with this arc. The periodic spline retains
its continuous tangent and curvature, and every transfer endpoint stays fixed.

Line 16 now approaches Академическая and Новаторская through native cubic
curves with matching tangent directions at every join. Its transfer markers
are respectively 24.7 and 21.3 units from their line 6 / БКЛ partners.
Вавиловская is raised onto the intervening arc. Only these three line 16
markers move in this refinement; the partner markers, Крымская, ЗИЛ and the
stations after Новаторская keep their positions. Новаторская's shared caption
sits beside the compact hub, with its former long leader removed.

The Чистые пруды / Тургеневская / Сретенский бульвар triangle has sides of
20.7–30.6 units. Сретенский бульвар slides along the existing straight line 10
track; the other two markers keep their positions. Separate nearby captions
and a short leader identify each station. Китай-город on line 6 similarly
moves along its existing track, to within 22.5 units of the line 7 marker.
These central adjustments preserve all track contours and transfer records.

Line 1's northern end now has a vertical terminal section, parallel to the
vertical runs of line 15, followed by a southwest bend. Бульвар Рокоссовского
sits outside МЦК as in the reference; the northern stem crosses the ring before
Черкизовская. The first four line 1 markers follow the revised approach,
while Красносельская and the rest of the route keep their positions. Existing
МЦК and БКЛ transfers retain their station IDs and are redrawn to the moved
markers. This restores the northern line 1 / МЦК crossing, so the pair now has
two geometric crossings, including the unchanged southern one. A geometric
crossing adds no transfer record. The terminal badge and nearby Локомотив
caption have independent anchors to keep the cluster readable.
The two МЦК markers at Бульвар Рокоссовского and Локомотив sit farther apart
along the same ring. The two pairs are about 24–25 units apart and use the
same outlined connectors as the Чистые пруды transfer triangle. Both retain
their walking transfer designation in the data and accessible labels.

Station positions deliberately move with the refined routes. Each station's
`route_fraction` carries its original ordered position into the revised route;
station order and IDs are unchanged. All 98 transfer IDs, endpoint station IDs
and transfer types are unchanged, and connector geometry is rebuilt from the
new station coordinates. Other crossing patterns are retained. One intentional
exception is the removed route crossing between 4А and 17 at the City hub,
where the transfer still connects the same station IDs. Another is the old
visual contact between line 3 and the line 17 terminal: Бульвар Генерала
Карбышева is now placed in the gap between lines 3 and 7, with 70 units of
clearance from line 3. Its `terminal_position` applies after refinement. All
other station coordinates and all transfer connector endpoints are unchanged
by this terminal-only correction. The geometry revision is exported in `layout` and in each
line's `geometry` metadata.

Text remains normal size with independent anchors and optional leaders. The
label-layout JSON stores native coordinates for labels adjusted after the
initial geometry refinement, before the final southern expansion. That pass
translates captions with their markers and sets the southern captions locally.
Its revision must match the geometry helper. No
font, bitmap or automatic text-layout dependency is required to rebuild.

All 18 route groups have `station_coverage: complete`. Same-name interchange
stations have separate markers and may share one visible label. Walking
connections generally use dashed strokes. The integrated Крымская
interchange uses the metro transfer symbol. Both Зорге and Панфиловская connect to Октябрьское Поле, consistent
with the [operator's directory](https://mosmetro.ru/passengers/information/stations/199).

Lines 1, 2, 7 and 9 retain their original CSV IDs. БКЛ order comes from the CSV;
its canonical IDs have `(11)` suffixes and `routing_id` preserves source IDs.
Other station names and sequences follow the supplied reference, with canonical
line suffixes. Display names normalize ё
and distinguish line 16 Коммунарка from Новомосковская. Line 1 uses Новомосковская in routing and retains
the historical Коммунарка key only in the artwork. Потапово is the last stop.
БКЛ has 29 ring stations; its former two-station branch is
represented on line 17 as in the reference.

The JSON `summary` gives station, transfer and complete route-group counts.
Transfer geometry is generated directly from its endpoint stations. Each SVG
station group has `data-station-id` and `data-line` attributes. Line 7 preserves
its placement metadata as `source_segment` and `source_fraction`.

Verification covers station order and counts, the continuous northern line 10
tangents and fixed transfer anchors, closed rings with continuous
tangents and curvature, station-to-route alignment, transfer endpoints,
unchanged connectivity and pairwise line crossings, the Киевская branch join,
the clear horizontal City walking connection, unique SVG IDs, deterministic
builds, southern station spacing and transfer-label placement, and label/marker
spacing. Run the
geometry regressions with the standard library:

```sh
python3 -m unittest discover -s tests -p test_metro_geometry.py -v
```

The route interface uses this SVG directly. After rebuilding the schema, run
`python3 scripts/build_map_overlay.py` to regenerate `stations.json` for the
stations in `lines.csv`. The routing database covers eighteen lines and branches.
