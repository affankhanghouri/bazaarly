from fastapi import APIRouter
from backend.src.services.search_service import search_products, search_products_fast

router = APIRouter()


@router.get("/search/")
def search(q: str = ""):
    results = search_products(q)
    return {"results": results}


@router.get("/search/fast/")
def search_fast(q: str = ""):
    results = search_products_fast(q)
    return {"results": results, "source": "db", "is_partial": True}