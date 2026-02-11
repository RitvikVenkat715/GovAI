-- NYC Misalignment MVP Database Schema

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Projects table
CREATE TABLE projects (
    project_id VARCHAR(255) PRIMARY KEY,
    source_project_id VARCHAR(255) NOT NULL,
    source VARCHAR(100) NOT NULL,
    agency VARCHAR(255),
    project_name VARCHAR(500) NOT NULL,
    description TEXT,
    category VARCHAR(100),
    borough VARCHAR(50),
    community_district VARCHAR(20),
    lat DECIMAL(10, 8),
    lon DECIMAL(11, 8),
    start_date_planned DATE,
    end_date_planned DATE,
    start_date_actual DATE,
    end_date_actual DATE,
    status VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Project financials table
CREATE TABLE project_financials (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id VARCHAR(255) NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    fiscal_year INTEGER NOT NULL,
    budget_planned NUMERIC(15, 2),
    budget_current NUMERIC(15, 2),
    commitments_planned NUMERIC(15, 2),
    commitments_actual NUMERIC(15, 2),
    expenditures_cumulative NUMERIC(15, 2),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id, fiscal_year)
);

-- Project milestones table
CREATE TABLE project_milestones (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id VARCHAR(255) NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    milestone_type VARCHAR(100) NOT NULL,
    planned_date DATE,
    actual_date DATE,
    phase VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Transit signals table (daily aggregates)
CREATE TABLE transit_signals_daily (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    date DATE NOT NULL,
    route_or_line VARCHAR(50) NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    metric_value NUMERIC(10, 4),
    source VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, route_or_line, metric_name, source)
);

-- Misalignment scores table
CREATE TABLE misalignment_scores (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id VARCHAR(255) NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    score NUMERIC(5, 2) NOT NULL CHECK (score >= 0 AND score <= 100),
    score_components JSONB,
    computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    model_version VARCHAR(50) DEFAULT 'v0',
    UNIQUE(project_id, computed_at, model_version)
);

-- Indexes for performance
CREATE INDEX idx_projects_agency ON projects(agency);
CREATE INDEX idx_projects_category ON projects(category);
CREATE INDEX idx_projects_borough ON projects(borough);
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_financials_project_id ON project_financials(project_id);
CREATE INDEX idx_financials_fiscal_year ON project_financials(fiscal_year);
CREATE INDEX idx_milestones_project_id ON project_milestones(project_id);
CREATE INDEX idx_milestones_planned_date ON project_milestones(planned_date);
CREATE INDEX idx_transit_signals_date ON transit_signals_daily(date);
CREATE INDEX idx_transit_signals_route ON transit_signals_daily(route_or_line);
CREATE INDEX idx_scores_project_id ON misalignment_scores(project_id);
CREATE INDEX idx_scores_computed_at ON misalignment_scores(computed_at DESC);
CREATE INDEX idx_scores_score ON misalignment_scores(score DESC);

-- Full-text search index on project names
CREATE INDEX idx_projects_name_search ON projects USING gin(to_tsvector('english', project_name));

