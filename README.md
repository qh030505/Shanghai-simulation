# Shanghai Encounter Simulator

A local-first web game that simulates two walkers on the Shanghai network and estimates the chance of meeting.

## Features
- Click the map to select A/B points, drag markers to refine
- Monte Carlo random walk on Shanghai network
- Modes: random, toward_each_other, toward_poi
- Transport: walk, drive, transit (approx)
- Results: meet probability, average meet time, hotspots
- FastAPI backend, Vite + Leaflet frontend

## Data preparation (OSM)
1) Download the Shanghai extract from Geofabrik:

```
https://download.geofabrik.de/asia/china/shanghai-latest.osm.pbf
```

Example:

```bash
curl -L -o data/shanghai.osm.pbf https://download.geofabrik.de/asia/china/shanghai-latest.osm.pbf
```

2) Build the walk + drive graphs:

```bash
python scripts/build_graph.py --input data/shanghai.osm.pbf
```

Default outputs:
- `data/shanghai_walk_graph.gpickle`
- `data/shanghai_drive_graph.gpickle`

## Local run (two terminals)
Backend:

```bash
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000 --host 0.0.0.0
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### One-line note about tiles
`tile.openstreetmap.org` is only for development and low-traffic testing. For production, use your own tile server or a commercial provider that allows high-volume usage.

## API
- `POST /api/simulate`

Request:

```json
{
  "a": {"lat": 31.2304, "lng": 121.4737},
  "b": {"lat": 31.2204, "lng": 121.4637},
  "transport": "walk",
  "mode": "random",
  "runs": 3000,
  "seed": 42
}
```

Response:

```json
{
  "meet_prob": 0.21,
  "avg_minutes": 83.4,
  "hotspots": [{"lat": 31.2234, "lng": 121.445, "count": 18}]
}
```

- `GET /api/health` returns `{ "status": "ok" }`

## Privacy
- No address input, only map coordinates
- Backend does not persist raw coordinates
- Cache keys round coordinates to 4 decimals and only store aggregated results

## License and attribution
- Map data: (c) OpenStreetMap contributors, licensed under ODbL

## Notes on simulation
- Time step: 1 minute
- Max duration: 480 minutes
- Meet condition: distance <= 100 m at any time in a minute
- Immediate backtracking is avoided unless the node has only one neighbor
- Toward modes double weight for edges that reduce distance to target
- Hotspots aggregate meeting points by rounding to 4 decimals
- transit uses the driving graph with a lower speed to approximate public transport
