# Project Setup

## I. Run or Test Locally
Requires:
* Python 3.10
* Docker Desktop 

### 1. Create & Activate Environment  
```bash
python3.10 -m venv venv    # Pin to v3.10
source venv/bin/activate   # Mac/Linux
venv\Scripts\activate.bat  # Windows
```

### 2. Install Dependencies & Playwright Browsers
```bash
pip install -r requirements.txt
playwright install
```

### 3. Calculation-Only Tests (No Database Required)
```bash
pytest tests/unit/test_calculator.py
```

### 4. PostgreSQL Test Setup & Running Full Test Suite Locally
Start the PostgreSQL container (`User: postgres` / `Password: postgres` / `Database: fastapi_db` on `localhost:5432`, matching `docker-compose.yml`):
```bash
docker compose up -d db  # Run PostgreSQL container in detached mode
docker compose ps        # List all running containers in current project
```
Run integration test that verifies that the saved record belongs to the signed-in user.
```bash
pytest tests/integration/test_ownership.py
```

Run the PostgreSQL integration and end-to-end tests:
```bash
pytest tests/integration/
pytest tests/e2e/
```
Run all tests (Requires Database):
```bash
pytest
```

### 5. Container Order
Start and initialize the db container before running the full stack to ensure correct initialization:
```bash
docker compose up -d db
docker compose stop db
docker compose up --build
```
Run the final command in a split terminal without `-d` if live log auditing is needed.

### 6. Run Application Locally 
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## II. DockerHub & CI/CD 
* DockerHub URL: https://hub.docker.com/repository/docker/nosaomoregie/601_m12no
* Matching Docker Image Tag: `nosaomoregie/601_m12no:latest` and `nosaomoregie/601_m12no:<commit-sha>` where 40 character `<commit-sha>` can be found in latest `deploy` under `Actions` in `Run actions/checkout@v4` as the last line.
* Matching Workflow: `CI/CD` (`.github/workflows/test.yml` on branch `revision`)

### Direct Run-and-Tag Pair
Pull the tagged image, then run that same tag against the PostgreSQL container from `docker-compose.yml`:
```bash
docker pull nosaomoregie/601_m12no:latest
docker compose up -d db
docker run --rm -p 8000:8000 \
  --network is601851m12no_app-network \
  -e DATABASE_URL=postgresql://postgres:postgres@db:5432/fastapi_db \
  nosaomoregie/601_m12no:latest
```
Replace `latest` with `<commit-sha>` in both commands to run an exact build. Check the app at http://localhost:8000/health and http://localhost:8000/docs.

Note: the `web` service from `docker compose up` also uses port `8000`; stop it first (`docker compose stop web`) or map another port (e.g. `-p 8001:8000`). The network name `is601851m12no_app-network` is `<project-folder>_app-network`; confirm with `docker network ls`.
