from pathlib import Path

folders = [
    "frontend/app",
    "frontend/components",
    "frontend/lib",
    "frontend/public",

    "backend/src/api",
    "backend/src/services",
    "backend/src/models",
    "backend/src/db",
    "backend/src/config",
    "backend/src/utils",

    "scraper/priceoye",
    "scraper/daraz",
    "scraper/jobs",
    "scraper/common",
]

files = [
    "frontend/package.json",
    "frontend/.env.local",

    "backend/src/main.py",
    "backend/src/api/__init__.py",
    "backend/src/api/search.py",
    "backend/src/services/__init__.py",
    "backend/src/services/search_service.py",
    "backend/src/models/__init__.py",
    "backend/src/db/__init__.py",
    "backend/src/config/__init__.py",
    "backend/src/config/settings.py",
    "backend/src/utils/__init__.py",
    "backend/requirements.txt",

    "scraper/priceoye/__init__.py",
    "scraper/priceoye/scraper.py",
    "scraper/daraz/__init__.py",
    "scraper/daraz/scraper.py",
    "scraper/jobs/__init__.py",
    "scraper/jobs/run_scrapers.py",
    "scraper/common/__init__.py",
    "scraper/requirements.txt",

    "docker-compose.yml",
    ".env.example",
    ".gitignore",
    "README.md",
]

for folder in folders:
    Path(folder).mkdir(parents=True, exist_ok=True)

for file in files:
    path = Path(file)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)

print("Bazaarly project structure created successfully.")