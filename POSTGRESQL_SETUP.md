# PostgreSQL Setup Guide for macOS

## Option 1: Install via Homebrew (Recommended)

### Step 1: Check if Homebrew is installed
```bash
brew --version
```

If you see a version number, skip to Step 2. If not, install Homebrew:
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### Step 2: Install PostgreSQL
```bash
brew install postgresql@15
```

Or for the latest version:
```bash
brew install postgresql
```

### Step 3: Start PostgreSQL service
```bash
brew services start postgresql@15
```

Or if you installed the latest version:
```bash
brew services start postgresql
```

### Step 4: Create database and user
```bash
# Create a database user (replace 'your_username' with your macOS username)
createuser -s your_username

# Create the database
createdb nyc_misalignment
```

### Step 5: Verify installation
```bash
psql -d nyc_misalignment -c "SELECT version();"
```

---

## Option 2: Install PostgreSQL.app (GUI)

1. Download from: https://postgresapp.com/
2. Install and open the app
3. Click "Initialize" to create a new server
4. The default user is your macOS username
5. Open Terminal and run:
   ```bash
   # Add PostgreSQL to your PATH (add this to ~/.zshrc)
   export PATH="/Applications/Postgres.app/Contents/Versions/latest/bin:$PATH"
   
   # Then create the database
   createdb nyc_misalignment
   ```

---

## Option 3: Use Docker (If you have Docker installed)

```bash
# Run PostgreSQL in a container
docker run --name nyc-postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=nyc_misalignment \
  -p 5432:5432 \
  -d postgres:15

# Your DATABASE_URL would be:
# postgresql://postgres:postgres@localhost:5432/nyc_misalignment
```

---

## After Installation

1. **Create the database schema**:
   ```bash
   cd /path/to/GovAI
   psql nyc_misalignment < db/schema.sql
   ```
   (Replace `/path/to/GovAI` with the actual path to your project directory)

2. **Update your `.env` file**:
   ```
   DATABASE_URL=postgresql://your_username@localhost:5432/nyc_misalignment
   ```
   
   Replace `your_username` with your macOS username (usually the same as your home directory name).

3. **Test the connection**:
   ```bash
   psql nyc_misalignment
   ```
   
   You should see a prompt like: `nyc_misalignment=#`
   Type `\q` to exit.

---

## Troubleshooting

**"psql: command not found"**
- Make sure PostgreSQL is in your PATH
- For Homebrew: `echo 'export PATH="/opt/homebrew/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc`
- For Postgres.app: Add the export line shown in Option 2

**"Connection refused"**
- Make sure PostgreSQL is running: `brew services list` (should show postgresql as "started")
- Or start it: `brew services start postgresql@15`

**"Database does not exist"**
- Create it: `createdb nyc_misalignment`

**"Password authentication failed"**
- On macOS with Homebrew, PostgreSQL uses "trust" authentication by default
- Your DATABASE_URL should NOT include a password: `postgresql://username@localhost:5432/nyc_misalignment`
- If you need a password, you can set one up, but it's not required for local development

