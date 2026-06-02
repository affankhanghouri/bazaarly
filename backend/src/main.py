from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.src.api.search import router as search_router
from backend.src.api.products import router as products_router
from backend.src.api.watchlist import router as watchlist_router
from backend.src.api.alerts import router as alerts_router
from backend.src.api.notifications import router as notifications_router

app = FastAPI(title="Bazaarly API", version="0.1.0")

# FIX [HIGH]: allow_origins=["*"] combined with allow_credentials=True is an
# invalid CORS configuration. Browsers reject credentialed cross-origin requests
# when the origin is a wildcard, so all authenticated API calls from the
# frontend would silently fail in production.
#
# Replace the values below with your actual frontend origins.
# For local development add "http://localhost:3000" (or whatever port your
# frontend uses). For production add your deployed domain.
#
# If you genuinely need to allow any origin AND don't use cookies/auth headers
# cross-origin, you can set allow_credentials=False and keep allow_origins=["*"].

ALLOWED_ORIGINS = [
    "http://localhost:3000",   # local frontend dev server
    "http://localhost:5173",   # Vite default port
    "https://bazaarly.com",    # production domain — update before deploying
    "https://www.bazaarly.com",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(search_router)
app.include_router(products_router)
app.include_router(watchlist_router)
app.include_router(alerts_router)
app.include_router(notifications_router)


@app.get("/")
def root():
    return {"message": "Bazaarly backend is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}