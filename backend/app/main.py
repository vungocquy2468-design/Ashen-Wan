from fastapi import FastAPI

from app.api.router import router

app = FastAPI(title="Ashen Wan API", version="0.1.0")
app.include_router(router)


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "Ashen Wan API", "docs": "/docs"}
