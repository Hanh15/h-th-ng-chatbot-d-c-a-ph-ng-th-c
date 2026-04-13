# Pharma Assistant - Run Guide

## 1) Requirements

- Docker Desktop (Windows)
- OpenAI API key

## 2) Clone and configure

1. Clone this repository.
2. Create `.env` in project root.
3. Add at least:

```env
OPENAI_API_KEY=your_key_here
```

## 3) Start system

Run in project root:

```powershell
docker-compose up -d
```

To force rebuild images:

```powershell
docker-compose up --build -d
```

## 4) Check status

```powershell
docker-compose ps
```

Expected services:

- backend (port 8000)
- frontend (port 3000)
- redis (port 6379)
- neo4j (ports 7474, 7687)
- celery_worker

## 5) Open app

- UI: http://localhost:3000
- Backend health: http://localhost:8000/api/health

Note: Backend may take time to warm up on first start.

## 6) View logs (if needed)

```powershell
docker-compose logs -f backend
docker-compose logs -f frontend
```

## 7) Stop system

```powershell
docker-compose down
```

## 8) Common recovery

If Docker build cache gets corrupted:

```powershell
docker builder prune -af
docker-compose up --build -d
```
