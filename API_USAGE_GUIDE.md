# NYC Misalignment API - Usage Guide

## What This API Does

The **NYC Misalignment API** detects misalignment between capital spending/schedules and observable results for NYC public projects. It helps identify:

- **Where spending is increasing while delivery/results lag**
- **Projects showing chronic delays, cost growth, or weak outcomes**
- **Correlations between project timelines and service reliability**

---

## How the System Works

### 1. **Data Ingestion**
- Pulls NYC capital project data from NYC Open Data (Socrata)
- Fetches real-time transit performance from MTA GTFS-RT feeds
- Stores everything in PostgreSQL database

### 2. **Misalignment Scoring**
- Computes a **Misalignment Score (0-100)** for each project
- Higher scores = more misalignment (delays, cost overruns, etc.)
- Score components:
  - **Delay %**: How far behind schedule
  - **Cost Growth %**: Budget overruns
  - **Spend Velocity Anomaly**: Spending too fast/slow vs progress
  - **Stall Detection**: Time since last update

### 3. **API Endpoints**
Provides RESTful API to query and analyze the data

---

## API Endpoints Explained

### **Projects Endpoints**

#### `GET /api/v1/projects` - List Projects
**What it does**: Returns a paginated list of NYC capital projects with filtering options.

**How to use**:
- **Query Parameters**:
  - `agency`: Filter by agency (e.g., "DOT", "DOHMH")
  - `category`: Filter by project category
  - `borough`: Filter by borough (e.g., "Manhattan", "Brooklyn")
  - `min_score`: Only show projects with misalignment score >= this value
  - `q`: Search project names (text search)
  - `page`: Page number (default: 1)
  - `page_size`: Results per page (default: 50, max: 100)

**Example**:
```
GET /api/v1/projects?borough=Brooklyn&min_score=50&page=1&page_size=20
```
Returns Brooklyn projects with high misalignment scores.

---

#### `GET /api/v1/projects/{project_id}` - Get Project Details
**What it does**: Returns detailed information about a specific project.

**Returns**:
- Project metadata (name, agency, status, dates)
- Financial records (budgets, commitments, expenditures)
- Milestones (planned vs actual dates)
- Latest misalignment score

**Example**:
```
GET /api/v1/projects/nyc_open_data::12345
```

---

#### `GET /api/v1/projects/{project_id}/timeseries` - Get Timeline Data
**What it does**: Returns financial and milestone data over time for a project.

**Use case**: Create charts showing:
- Budget vs actual spending over time
- Planned vs actual milestone dates
- Cost growth trends

---

#### `POST /api/v1/projects/{project_id}/compute-score` - Compute Score
**What it does**: Manually trigger misalignment score computation for a project.

**Use case**: Recalculate scores after data updates or when testing new scoring models.

---

### **Scores Endpoints**

#### `GET /api/v1/scores/leaderboard` - Get Leaderboard
**What it does**: Returns ranked list of projects by misalignment score (highest first).

**Query Parameters**:
- `group_by`: Group results by "agency", "category", or "borough"
- `limit`: Number of results (default: 100, max: 1000)
- `min_score`: Minimum score threshold

**Example**:
```
GET /api/v1/scores/leaderboard?group_by=agency&limit=50
```
Returns top 50 projects grouped by agency.

**Use case**: 
- Identify worst-performing projects
- Compare agencies
- Find problem areas

---

#### `GET /api/v1/scores/{project_id}` - Get Score History
**What it does**: Returns historical misalignment scores for a project.

**Use case**: Track how a project's misalignment score changes over time.

---

### **Transit Endpoints**

#### `GET /api/v1/transit/metrics` - Get Transit Metrics
**What it does**: Returns transit performance metrics (headway irregularity, delays, etc.).

**Query Parameters**:
- `line`: Filter by route/line (e.g., "1", "A", "L")
- `start`: Start date
- `end`: End date

**Use case**: Correlate transit performance with nearby capital projects.

---

## How to Use the API

### 1. **Interactive Testing (Swagger UI)**
You're already looking at it! Visit: http://localhost:8000/docs

- Click "Try it out" on any endpoint
- Fill in parameters
- Click "Execute"
- See the response

### 2. **Using cURL**
```bash
# Get all projects
curl http://localhost:8000/api/v1/projects

# Get leaderboard
curl http://localhost:8000/api/v1/scores/leaderboard?limit=10

# Get project details
curl http://localhost:8000/api/v1/projects/nyc_open_data::0
```

### 3. **Using Python**
```python
import requests

# Get projects
response = requests.get('http://localhost:8000/api/v1/projects', params={
    'borough': 'Brooklyn',
    'min_score': 50
})
projects = response.json()

# Get leaderboard
response = requests.get('http://localhost:8000/api/v1/scores/leaderboard')
leaderboard = response.json()
```

### 4. **Using JavaScript/Frontend**
```javascript
// Fetch projects
const response = await fetch('http://localhost:8000/api/v1/projects?min_score=50');
const data = await response.json();
console.log(data.projects);
```

---

## Example Use Cases

### 1. **Find Problem Projects**
```
GET /api/v1/scores/leaderboard?limit=20&min_score=70
```
Shows top 20 most misaligned projects.

### 2. **Agency Comparison**
```
GET /api/v1/scores/leaderboard?group_by=agency
```
Compare misalignment across different agencies.

### 3. **Neighborhood Analysis**
```
GET /api/v1/projects?borough=Queens&min_score=60
```
Find problematic projects in Queens.

### 4. **Project Investigation**
```
GET /api/v1/projects/{project_id}
GET /api/v1/projects/{project_id}/timeseries
```
Deep dive into a specific project's details and timeline.

---

## Response Format

All endpoints return JSON. Example project response:

```json
{
  "projects": [
    {
      "project_id": "nyc_open_data::12345",
      "project_name": "Brooklyn Bridge Repairs",
      "agency": "DOT",
      "borough": "Brooklyn",
      "status": "In Progress",
      "start_date_planned": "2024-01-01",
      "end_date_planned": "2024-12-31",
      "start_date_actual": "2024-02-15",
      "end_date_actual": null,
      "lat": 40.7061,
      "lon": -73.9969
    }
  ],
  "total": 13638,
  "page": 1,
  "page_size": 50
}
```

---

## Next Steps for Using the API

1. **Explore the Data**: Use Swagger UI to browse projects
2. **Build a Frontend**: Create a web app using these endpoints
3. **Create Visualizations**: Use timeseries data for charts
4. **Set Up Alerts**: Monitor high-score projects
5. **Generate Reports**: Export leaderboard data for stakeholders

