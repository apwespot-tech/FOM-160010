from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import engine, get_db
from models import Category, Impression, User, UserAchievement
from schemas import ( CategoryResponse, CategoryCreate, ImpressionResponse, ImpressionCreate, ImpressionUpdate, UserCreate, UserLogin, UserResponse, ImpressionCreatedResponse )
from auth import hash_password, verify_password, create_access_token, decode_access_token


class UTF8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"


security = HTTPBearer(auto_error=False)

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Необходима авторизация",
        )
    token = credentials.credentials

    try:
        user_id = decode_access_token(token)
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Недействительный или просроченный токен",
        )

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Пользователь не найден",
        )

    return user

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

@app.post("/api/auth/register", status_code=201)
def register_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
):
    existing_user = (
        db.query(User)
        .filter(
            (User.email == user_data.email.lower())
            | (User.username == user_data.username)
        )
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Пользователь с такой почтой или именем уже существует",
        )

    new_user = User(
        username=user_data.username,
        email=user_data.email.lower(),
        password_hash=hash_password(user_data.password),
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # При первой регистрации передаём существующие записи новому пользователю.
    if db.query(User).count() == 1:
        db.query(Impression).filter(
            Impression.user_id.is_(None)
        ).update(
            {Impression.user_id: new_user.id},
            synchronize_session=False,
        )
        db.commit()

    token = create_access_token(new_user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": new_user.id,
            "username": new_user.username,
            "email": new_user.email,
        },
    }


@app.post("/api/auth/login")
def login_user(
    login_data: UserLogin,
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .filter(User.email == login_data.email.lower())
        .first()
    )

    if not user or not verify_password(
        login_data.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=401,
            detail="Неверная почта или пароль",
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": UserResponse.model_validate(user),
    }


@app.get("/api/auth/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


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
    current_user: User = Depends(get_current_user),
):
    query = db.query(Impression).filter(
        Impression.user_id == current_user.id
    )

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

@app.post("/api/impressions", response_model=ImpressionCreatedResponse, status_code=201)
def create_impression(
    impression: ImpressionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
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

    new_impression = Impression(
        **impression.model_dump(),
        user_id=current_user.id,
    )

    db.add(new_impression)
    db.commit()
    db.refresh(new_impression)

    new_achievements = check_user_achievements(
        db,
        current_user.id,
    )
    db.commit()

    return {
        "impression": new_impression,
        "new_achievements": new_achievements,
    }

@app.get(
    "/api/impressions/{impression_id}",
    response_model=ImpressionResponse,
)
def get_impression(
    impression_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    impression = (
        db.query(Impression)
        .filter(
            Impression.id == impression_id,
            Impression.user_id == current_user.id,
        )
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
    current_user: User = Depends(get_current_user),
):
    impression = (
        db.query(Impression)
        .filter(
            Impression.id == impression_id,
            Impression.user_id == current_user.id,
        )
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
    current_user: User = Depends(get_current_user),
):
    impression = (
        db.query(Impression)
        .filter(
            Impression.id == impression_id,
            Impression.user_id == current_user.id,
        )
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

def check_user_achievements(db: Session, user_id: int):
    user_impressions = (
        db.query(Impression)
        .filter(Impression.user_id == user_id)
        .all()
    )

    impression_count = len(user_impressions)

    category_count = len({
        impression.category_id
        for impression in user_impressions
    })

    achievements = [
        {
            "id": "first-impression",
            "title": "Первое впечатление",
            "description": "Ты сохранил своё первое впечатление",
            "condition": impression_count >= 1,
        },
        {
            "id": "collector",
            "title": "Коллекционер",
            "description": "В твоей коллекции уже 5 впечатлений",
            "condition": impression_count >= 5,
        },
        {
            "id": "explorer",
            "title": "Исследователь",
            "description": "Ты собрал впечатления в 5 разных категориях",
            "condition": category_count >= 5,
        },
    ]

    existing = {
        item.achievement_id
        for item in db.query(UserAchievement)
        .filter(UserAchievement.user_id == user_id)
        .all()
    }

    new_achievements = []

    for achievement in achievements:
        if achievement["condition"] and achievement["id"] not in existing:
            db.add(
                UserAchievement(
                    user_id=user_id,
                    achievement_id=achievement["id"],
                )
            )
            new_achievements.append({
                "id": achievement["id"],
                "title": achievement["title"],
                "description": achievement["description"],
            })

    return new_achievements

@app.get("/api/achievements")
def get_achievements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    check_user_achievements(db, current_user.id)
    db.commit()
    
    earned = {
        item.achievement_id
        for item in db.query(UserAchievement)
        .filter(UserAchievement.user_id == current_user.id)
        .all()
    }

    achievements = [
        {
            "id": "first-impression",
            "title": "Первое впечатление",
            "description": "Ты сохранил своё первое впечатление",
        },
        {
            "id": "collector",
            "title": "Коллекционер",
            "description": "В твоей коллекции уже 5 впечатлений",
        },
        {
            "id": "explorer",
            "title": "Исследователь",
            "description": "Ты собрал впечатления в 5 разных категориях",
        },
    ]

    return [
        {
            **achievement,
            "unlocked": achievement["id"] in earned,
        }
        for achievement in achievements
    ]