from fastapi import FastAPI

app = FastAPI(title="Products API", version="1.0.0")

PRODUCTS = [
    {"id": 1, "category": "books", "price": 10},
    {"id": 2, "category": "office", "price": 15},
    {"id": 3, "category": "books", "price": 20},
    {"id": 4, "category": "books", "price": 30},
    {"id": 5, "category": "office", "price": 40},
    {"id": 6, "category": "books", "price": 50},
]


@app.get("/products")
def list_products():
    return PRODUCTS
