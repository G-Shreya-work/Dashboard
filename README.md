# Service Usage Operations Dashboard

A small operations dashboard for reviewing 30 days of usage across the supplied services. The Angular page calls a Flask API, summarizes traffic, errors, latency, and cost, and surfaces data-quality warnings before the rollups.

## Technologies

- Angular 18, TypeScript, and Angular `HttpClient`
- Python 3.10+ and Flask
- pytest for backend data handling
- npm workspaces and `concurrently` for the one-command development launch

## Prerequisites

- Node.js 20.11 or newer and npm
- Python 3.10 or newer

## Setup and startup

No environment variables or secrets are required.

From a clean clone, create and activate a Python environment, install Flask and pytest, and install the locked npm dependencies.

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
npm ci
npm run dev
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm ci
npm run dev
```

Keep the Python virtual environment activated while running `npm run dev`. That command starts both processes:

- Flask API at `http://127.0.0.1:5000`
- Angular dashboard at `http://127.0.0.1:4200`

Angular proxies `/api` requests to Flask through `frontend/proxy.conf.json`. There is no separate API-start command required for normal development.

## Tests

With the Python environment activated:

```bash
python -m pytest -v
```

To compile the frontend independently:

```bash
npm run build --workspace frontend
```

The pytest suite is divided across independent unit/API tests. It covers service-name normalization, exact duplicates, conflicting duplicates, null/missing latency, negative cost, unsorted dates, missing service-days, API response contracts, 238/236/237 metric counts, and the worsening-trend rule.

## Data handling

The source `data/service-usage.json` is read-only and is never rewritten. The API returns all source rows, normalized service names, original service spelling, quality flags, rollups, and warning counts. Records are sorted chronologically for display; their source indexes remain available.

- Service names are trimmed and lowercased for grouping and filtering.
- Identical rows with the same date, normalized service, and region are both returned, but only one contributes to rollups.
- Conflicting rows with the same date/service/region are returned and both excluded from rollups because the source does not establish which value is correct.
- Missing or invalid p95 values are omitted from the arithmetic mean of valid daily p95 values; this is not a combined percentile.
- Negative or missing costs are omitted from cost totals without removing otherwise valid request/error counts.
- Invalid dates, invalid request/error counts, and rows where errors exceed requests are preserved but excluded from rollups.
- Error rate is total valid errors divided by total valid requests. Missing service-days are not synthesized.
- A service is flagged as worsening only when both its mean p95 and combined error rate rise at least 50% between its first and last three valid service-days; fewer than two valid p95 values in either window disables the comparison.

## Metric definitions

- **238 rollup service-days:** valid rows after exact duplicates are counted once and conflicting duplicate groups are excluded.
- **236 latency records:** 238 valid service-days minus the two rows with null p95 values.
- **237 cost records:** 238 valid service-days minus the one row with a negative cost.
- **Requests and errors:** sums of valid counts for included rows.
- **Error rate:** sum of errors divided by sum of requests.
- **Mean daily p95:** arithmetic mean of valid p95 values across included rows. It is not a percentile computed across all requests.

## Extending the dashboard

Column sorting can be added as local table state: maintain a sort key and ascending/descending direction, then sort `visibleServices` in the component or in a pure TypeScript function. A unit test can verify ascending/descending and tie behavior.

A per-service daily chart can use the existing `records` returned by `/api/usage`. Filter by service and date, sort chronologically, and render request/error or p95 series with Angular Chart.js or a dependency-free SVG. No backend API change is required for an initial read-only chart.

## Limitations and trade-offs

The dashboard covers the supplied fixed 30-day dataset and filters by service; it does not provide a date-range control, persistence, or notifications. The trend rule is an operational heuristic, not a statistical anomaly detector. The mean of daily p95 values is a simple descriptive average and should not be interpreted as a true overall p95. Conflicting duplicate groups are conservatively excluded from all rollups.

With more time, I would add a date-range filter and per-service trend comparisons with an explicit, testable alert rule.
