from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth, events, movies, votes, wheel



from app.routers import auth, events, movies, votes

app = FastAPI(title="Кинопятница API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(events.router)
app.include_router(movies.router)
app.include_router(votes.router)
app.include_router(wheel.router)


@app.get("/health")
def health():
    return {"status": "ok"}