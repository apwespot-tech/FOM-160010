from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import engine, get_db
from models import Category, Impression
from schemas import ( CategoryResponse, CategoryCreate, ImpressionResponse, ImpressionCreate, ImpressionUpdate )


class UTF8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"
app = FastAPI(
    title="Коллекционер впечатлений API",
    description="Backend для приложения «Коллекционер впечатлений»",
    version="1.0.0",
    default_response_class=UTF8JSONResponse,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def read_root():
    return {"message": "Backend проекта работает!"}


@app.get("/api/health")
def health_check():
    return {"status": "ok"}

@app.get("/api/database")
def check_database():
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        return {"database": "connected", "test": result.scalar()}

@app.get("/api/categories", response_model=list[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    return db.query(Category).order_by(Category.id).all()

@app.post("/api/categories", response_model=CategoryResponse, status_code=201)
def create_category(category: CategoryCreate, db: Session = Depends(get_db)):
    existing_category = (
        db.query(Category)
        .filter(Category.name == category.name)
        .first()
    )

    if existing_category:
        raise HTTPException(
            status_code=400,
            detail="Категория с таким названием уже существует",
        )

    new_category = Category(name=category.name.strip())
    db.add(new_category)
    db.commit()
    db.refresh(new_category)

    return new_category



@app.get("/api/impressions", response_model=list[ImpressionResponse])
def get_impressions(
    search: str | None = None,
    category_id: int | None = None,
    is_favorite: bool | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Impression)

    if search:
        search_pattern = f"%{search.strip()}%"
        query = query.filter(
            (Impression.title.ilike(search_pattern))
            | (Impression.description.ilike(search_pattern))
        )

    if category_id is not None:
        query = query.filter(Impression.category_id == category_id)

    if is_favorite is not None:
        query = query.filter(Impression.is_favorite == is_favorite)

    return (
        query
        .order_by(Impression.date.desc(), Impression.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )



@app.post(
    "/api/impressions",
    response_model=ImpressionResponse,
    status_code=201,
)
def create_impression(
    impression: ImpressionCreate,
    db: Session = Depends(get_db),
):
    category = (
        db.query(Category)
        .filter(Category.id == impression.category_id)
        .first()
    )

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Категория не найдена",
        )

    new_impression = Impression(**impression.model_dump())

    db.add(new_impression)
    db.commit()
    db.refresh(new_impression)

    return new_impression


@app.get(
    "/api/impressions/{impression_id}",
    response_model=ImpressionResponse,
)
def get_impression(impression_id: int, db: Session = Depends(get_db)):
    impression = (
        db.query(Impression)
        .filter(Impression.id == impression_id)
        .first()
    )

    if not impression:
        raise HTTPException(
            status_code=404,
            detail="Впечатление не найдено",
        )

    return impression


@app.put(
    "/api/impressions/{impression_id}",
    response_model=ImpressionResponse,
)
def update_impression(
    impression_id: int,
    updated_data: ImpressionUpdate,
    db: Session = Depends(get_db),
):
    impression = (
        db.query(Impression)
        .filter(Impression.id == impression_id)
        .first()
    )

    if not impression:
        raise HTTPException(
            status_code=404,
            detail="Впечатление не найдено",
        )

    category = (
        db.query(Category)
        .filter(Category.id == updated_data.category_id)
        .first()
    )

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Категория не найдена",
        )

    for key, value in updated_data.model_dump().items():
        setattr(impression, key, value)

    db.commit()
    db.refresh(impression)

    return impression


@app.delete("/api/impressions/{impression_id}")
def delete_impression(
    impression_id: int,
    db: Session = Depends(get_db),
):
    impression = (
        db.query(Impression)
        .filter(Impression.id == impression_id)
        .first()
    )

    if not impression:
        raise HTTPException(
            status_code=404,
            detail="Впечатление не найдено",
        )

    db.delete(impression)
    db.commit()

    return {"message": "Впечатление успешно удалено"}
