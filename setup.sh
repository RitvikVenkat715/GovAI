#!/bin/bash
# Setup script for NYC Misalignment MVP

set -e

echo "Setting up NYC Misalignment MVP..."

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $python_version"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from .env.example..."
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo "Please edit .env file with your database credentials and API keys"
    else
        echo "Warning: .env.example not found. Please create .env manually."
    fi
fi

# Check if database exists (PostgreSQL)
echo ""
echo "Database setup:"
echo "Make sure PostgreSQL is running and create the database:"
echo "  createdb nyc_misalignment"
echo ""
echo "Then run the schema:"
echo "  psql nyc_misalignment < db/schema.sql"
echo ""

echo "Setup complete!"
echo ""
echo "To start the API server:"
echo "  cd backend"
echo "  source ../venv/bin/activate"
echo "  uvicorn app.main:app --reload"
echo ""
echo "API will be available at http://localhost:8000"
echo "API docs at http://localhost:8000/docs"

