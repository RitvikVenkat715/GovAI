# API Keys Setup Guide

Follow these steps to get all the API keys needed for the NYC Misalignment MVP.

## 1. NYC Open Data (Socrata) App Token

**Why**: Increases rate limits from 1,000 to 10,000 requests/hour. Highly recommended.

### Steps:
1. Go to https://data.cityofnewyork.us/
2. Click **"Sign Up"** in the top right (or **"Log In"** if you have an account)
3. After logging in, go to your profile: https://data.cityofnewyork.us/profile/app_tokens
4. Click **"Create New App Token"**
5. Give it a name (e.g., "NYC Misalignment MVP")
6. Copy the generated token
7. Add it to your `.env` file as: `SOCRATA_APP_TOKEN=your_token_here`

**Note**: You can use the API without a token, but you'll hit rate limits faster.

---

## 2. MTA API Key

**Status**: ✅ **NOT REQUIRED** - MTA feeds are now open access!

**Why**: MTA has made their real-time transit data feeds (GTFS-RT) publicly available without requiring API keys or authentication.

### What to do:
- **Nothing!** The MTA feeds can be accessed directly without any API key.
- The endpoints are already configured in the code.
- You can leave `MTA_API_KEY` empty in your `.env` file.

**Note**: The feeds are available at: https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/

---

## 3. Database Connection String

**Why**: Required to store all project data, financials, milestones, and scores.

### Format:
```
DATABASE_URL=postgresql://username:password@localhost:5432/nyc_misalignment
```

### Steps:
1. After PostgreSQL is set up (see below), you'll create a database
2. Replace `username` and `password` with your PostgreSQL credentials
3. The default port is `5432`
4. Database name will be `nyc_misalignment`

**Example**:
```
DATABASE_URL=postgresql://your_username@localhost:5432/nyc_misalignment
```

**Note**: On macOS with Homebrew, PostgreSQL typically uses "trust" authentication, so you don't need a password. If you do use a password, replace `your_username` and add `:your_password` after the username.

---

## Quick Setup Checklist

- [x] Get Socrata App Token (5 minutes) ✅
- [x] MTA API Key (NOT REQUIRED - feeds are open access) ✅
- [x] Set up PostgreSQL database ✅
- [x] Create `.env` file with Socrata token ✅
- [ ] Test connection and data ingestion

---

## After Getting Keys

1. ✅ `.env` file has been created with your Socrata token
2. Your `.env` should contain:
   ```
   DATABASE_URL=postgresql://your_username@localhost:5432/nyc_misalignment
   SOCRATA_APP_TOKEN=your_token_here
   MTA_API_KEY=  (not required - left empty)
   ```
   **Important**: Replace `your_username` with your actual PostgreSQL username and `your_token_here` with your actual Socrata app token.
3. ✅ Database is set up and ready
4. **Next step**: Test the setup and start ingesting data!

