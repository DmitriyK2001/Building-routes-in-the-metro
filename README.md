# Building routes in the Moscow metro

**English** | [Русский](README.ru.md)

A Python project for finding optimal routes and estimating travel times between Moscow Metro stations. It supports 309 stations across 18 lines and branches.

**[Try the live demo](https://moscow-metro-route-planner.animatedmarch128.chatgpt.site)**

## Getting started

Run the commands from the project root. Python 3.11 or later is required.

```bash
python3 -m pip install fire pandas streamlit
```

### Interactive map

```bash
python3 -m metro.map_ui
```

Open the address printed in the terminal, usually http://localhost:8502. If the port is busy, the server automatically selects an available port.

Select your departure and destination stations on the map or from the dropdown lists. The selected route is highlighted in line colors, with dashed transfer connections. The sidebar shows travel time, stations and transfers. The map supports zooming, scrolling, reversing the route and resetting the selection. Press Ctrl+C to stop the server.

Use the **EN / RU** switch to change the interface and map labels at any time. English is the default.

To specify a port, run `python3 command.py infer_map --port=8503`.

### Command line

```bash
python3 command.py infer "Чертановская" "Севастопольская"
```

Station names are entered in Russian. For stations with the same name, specify the line number, for example `Рижская (6)`. Both Cyrillic and Latin A are supported in branch numbers, such as `8А` and `8A`.

### Streamlit interface

```bash
python3 -m streamlit run command.py -- infer_web
```

The interface supports English and Russian, including station input in either language.

## How it works

The metro network is modeled as an undirected weighted graph. Stations are vertices, and edges represent travel between neighboring stations or transfers. Dijkstra's algorithm finds the shortest path by travel time.

## Data and project structure

The network covers lines 1, 2, 3, 4, 4A, 5, 6, 7, 8, 8A, 9, 10, 11, 12, 14, 15, 16 and 17.

All 393 travel and transfer weights are independently estimated using station coordinates, published line lengths and speeds, station depths, pedestrian paths and transfer layouts. Journey times are approximate and do not reflect live train schedules.

Sources include [Moscow Metro](https://mosmetro.ru/), [Moscow Transport](https://transport.mos.ru/), [Wikipedia](https://ru.wikipedia.org/wiki/Список_станций_Московского_метрополитена) and [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL). Individual sources and assumptions are documented in the estimation scripts.

| File or directory | Purpose |
| --- | --- |
| `lines.csv` | Station names and line membership |
| `neibs.json` | Additional connections, including transfers |
| `weights.json` | Travel and transfer times in minutes |
| `metro/algorithms/` | Shortest-path algorithm |
| `metro/routing.py` | Route calculation |
| `metro/map_ui.py` | Interactive map server |
| `metro/map_assets/` | Original SVG schematic and station geometry |
| `scripts/` | Travel-time estimation and map generation |
| `tests/` | Routing and map geometry tests |

## Development

The estimation scripts in `scripts/` calculate travel and transfer times in seconds. The routing database stores these values in minutes.

After editing the map geometry, regenerate the interactive overlay.

```bash
python3 scripts/build_map_overlay.py
```

Run the test suite with the following command.

```bash
python3 -m unittest discover -s tests -v
```

## Website deployment

Every push to `main` triggers [GitHub Actions](https://github.com/DmitriyK2001/Building-routes-in-the-metro/actions). The workflow runs the tests, generates the bilingual website from the project files and publishes a successful build to `website-release`. The ChatGPT Sites demo serves that release automatically.
