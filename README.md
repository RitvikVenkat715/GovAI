# NYC Capital Project Misalignment Analyzer

A data-driven platform that identifies and scores NYC capital projects based on schedule delays, cost overruns, and other risk factors. Built to increase transparency and accountability in public spending.

## What This Does

This application analyzes thousands of NYC capital projects from multiple agencies (DOE, DOT, DEP, DPR, DDC, HPD, and more) and calculates a **Misalignment Score** (0-100) for each project. Higher scores indicate projects with:

- **Schedule delays** - Projects running behind planned timelines
- **Cost overruns** - Budgets exceeding original estimates  
- **Data quality issues** - Missing critical information
- **Status anomalies** - Projects stuck in "Planned Not Started" for years
- **Age risks** - Projects that have been in progress too long

The platform provides an interactive dashboard with maps, leaderboards, and detailed project views to help identify problematic projects before they become major issues.

## Why It Matters

Public capital projects in NYC often face delays and cost overruns, but identifying which projects are at risk has traditionally required manual analysis. This tool:

- **Automates risk detection** - Identifies problematic projects automatically
- **Increases transparency** - Makes project data accessible and searchable
- **Enables accountability** - Helps stakeholders track project performance
- **Saves time** - No need to manually review thousands of projects

## Key Features

### 📊 Interactive Dashboard
- Overview metrics (total projects, flagged projects, average delays)
- Score distribution charts
- Agency breakdown visualizations

### 🗺️ Map View
- Geographic visualization of all projects
- Color-coded by misalignment score
- Filter by agency, borough, status, and score threshold

### 📈 Leaderboard
- Ranked list of projects by misalignment score
- Sortable and filterable
- Quick identification of highest-risk projects

### 🔍 Project Details
- Comprehensive project information
- Score breakdown by component (delay, cost, completeness, etc.)
- Timeline and financial data

### 🔌 RESTful API
- Programmatic access to all project data
- Filtering, sorting, and pagination
- Real-time score computation

## Quick Start

### Prerequisites
- Python 3.9+
- PostgreSQL 12+
- (Optional) NYC Open Data App Token for enhanced data access

### 1. Install Dependencies

```bash
cd backend
pip install -r ../requirements.txt
```

### 2. Set Up Database

```bash
# Create database
createdb nyc_misalignment

# Run schema
psql nyc_misalignment < db/schema.sql
```

### 3. Configure Environment

Create a `.env` file in the project root:

```bash
DATABASE_URL=postgresql://user:password@localhost/nyc_misalignment
SOCRATA_APP_TOKEN=your_token_here  # Optional
```

### 4. Load Data

```bash
cd backend
python run_ingestion.py
```

This will:
- Fetch project data from NYC Open Data
- Load financial and milestone information
- Compute misalignment scores for all projects

### 5. Start the API Server

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API will be available at:
- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

### 6. Start the Web Interface

```bash
cd ui/web
python3 -m http.server 3000
```

Dashboard will be available at:
- **Web UI**: http://localhost:3000

## How Misalignment Scoring Works

The scoring algorithm (v3) evaluates projects across **5 key factors**:

1. **Delay Score (35 points max)**
   - Calculates percentage of schedule overrun
   - Uses logarithmic scaling for better differentiation
   - Accounts for projects past their planned end dates

2. **Age Risk Score (20 points max)**
   - Flags projects that have been "In-Progress" or "PNS" too long
   - Compares actual duration to expected duration by project category

3. **Data Completeness Score (15 points max)**
   - Penalizes missing critical fields (dates, budgets, status)
   - Missing data indicates poor project management

4. **Anomaly Score (15 points max)**
   - Detects suspicious status patterns
   - Examples: "Complete" without end date, "PNS" for years

5. **Budget Score (15 points max)**
   - Based on cost growth percentage
   - Identifies projects exceeding original budgets

**Total Score Range**: 0-100
- **0-20**: Low risk, on track
- **21-40**: Moderate risk, needs attention
- **41-60**: High risk, significant issues
- **61-100**: Critical risk, major problems

## Data Sources

- **NYC Open Data (Socrata)**: Capital project schedules, budgets, and status
- **Multiple Agencies**: DOE, DOT, DEP, DPR, DDC, HPD, and others
- **Real-time Updates**: Data refreshed from official NYC sources

## API Endpoints

### Projects
- `GET /projects` - List all projects with filtering and sorting
- `GET /projects/{project_id}` - Get detailed project information
- `POST /projects/{project_id}/compute-score` - Recompute misalignment score

### Query Parameters
- `agency` - Filter by agency (e.g., "DOT", "DOE")
- `borough` - Filter by borough
- `status` - Filter by project status
- `min_score` - Minimum misalignment score threshold
- `sort_by` - Sort by score, name, agency, or date
- `page` - Page number for pagination
- `page_size` - Results per page (max 5000)

See [API_USAGE_GUIDE.md](API_USAGE_GUIDE.md) for detailed API documentation.

## Project Structure

```
GovAI/
├── backend/
│   ├── app/              # FastAPI application
│   │   ├── routes/       # API endpoints
│   │   ├── models.py     # Database models
│   │   └── schemas.py    # API schemas
│   ├── ingest/           # Data ingestion pipelines
│   │   ├── sources/      # Data source connectors
│   │   └── pipelines/    # ETL pipelines
│   └── scoring/          # Misalignment scoring algorithm
├── ui/
│   └── web/              # Web dashboard (HTML/CSS/JS)
├── db/
│   └── schema.sql        # Database schema
└── tests/                # Test suite
```

## Technology Stack

- **Backend**: FastAPI (Python)
- **Database**: PostgreSQL
- **Frontend**: HTML/CSS/JavaScript (Leaflet.js, Chart.js)
- **Data Sources**: NYC Open Data (Socrata API)

## Contributing

This is an active project. For setup details, see:
- [API_KEYS_SETUP.md](API_KEYS_SETUP.md) - API key configuration
- [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md) - Database setup guide
- [TESTING_GUIDE.md](TESTING_GUIDE.md) - Testing instructions

## License

MIT
