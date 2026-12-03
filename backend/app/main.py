from fastapi import FastAPI, HTTPException, Depends, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import timedelta

import models, schemas
from database import get_db
from auth import (
    verify_password, 
    get_password_hash, 
    create_access_token, 
    get_current_user
)
from config import settings

app = FastAPI(title="Книжный круговорот API")

@app.get("/")
def read_root():
    return {"message": "Книжный круговорот API работает"}

@app.get("/health")
def health_check():
    return {"status": "ok"}

# --- Пользователи ---
@app.post("/users/", response_model=schemas.UserResponse)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email уже зарегистрирован")
    
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        username=user.username, 
        email=user.email, 
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.post("/login", response_model=schemas.Token)  # ← ОДИН декоратор
def login(user_credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user_credentials.email).first()
    
    if not db_user or not verify_password(user_credentials.password, db_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(db_user.id)}, 
        expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me", response_model=schemas.UserResponse)
def get_current_user_info(current_user: models.User = Depends(get_current_user)):
    return current_user

# --- Книги ---
@app.post("/books/", response_model=schemas.BookResponse)
def create_book(
    book: schemas.BookCreate, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_book = models.Book(**book.model_dump(), owner_id=current_user.id)
    db.add(db_book)
    db.commit()
    db.refresh(db_book)
    return db_book

@app.get("/books/", response_model=List[schemas.BookResponse])
def read_books(
    skip: int = 0, 
    limit: int = 20,
    search: Optional[str] = Query(None, description="Поиск по названию/автору"),
    genre: Optional[str] = Query(None),
    available_only: Optional[bool] = Query(None),
    db: Session = Depends(get_db)
):
    query = db.query(models.Book)
    
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (models.Book.title.ilike(search_term)) | 
            (models.Book.author.ilike(search_term))
        )
    
    if genre:
        query = query.filter(models.Book.genre == genre)
    
    if available_only is not None:
        query = query.filter(models.Book.is_available == available_only)
    
    books = query.offset(skip).limit(limit).all()
    return books

@app.get("/books/{book_id}", response_model=schemas.BookResponse)
def read_book(book_id: int, db: Session = Depends(get_db)):
    db_book = db.query(models.Book).filter(models.Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    return db_book

@app.put("/books/{book_id}", response_model=schemas.BookResponse)
def update_book(
    book_id: int, 
    book: schemas.BookUpdate, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_book = db.query(models.Book).filter(models.Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    
    if db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет прав для редактирования этой книги")
    
    update_data = book.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_book, key, value)
    
    db.commit()
    db.refresh(db_book)
    return db_book

@app.delete("/books/{book_id}")
def delete_book(
    book_id: int, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_book = db.query(models.Book).filter(models.Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    
    if db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет прав для удаления этой книги")
    
    db.delete(db_book)
    db.commit()
    return {"message": "Книга удалена"}

# --- Эндпоинты для Заявок ---

@app.post("/requests/", response_model=schemas.BookRequestResponse, status_code=201)
def create_request(
    request: schemas.BookRequestCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_book = db.query(models.Book).filter(models.Book.id == request.book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    if db_book.owner_id == current_user.id:
        raise HTTPException(status_code=400, detail="Нельзя создать заявку на свою книгу")
    if not db_book.is_available:
        raise HTTPException(status_code=400, detail="Книга недоступна")

    # Проверка на дубликат активной заявки
    existing = db.query(models.BookRequest).filter(
        models.BookRequest.book_id == request.book_id,
        models.BookRequest.requester_id == current_user.id,
        models.BookRequest.status.in_([
            models.RequestStatus.PENDING,
            models.RequestStatus.APPROVED
        ])
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="У вас уже есть активная заявка на эту книгу")

    db_request = models.BookRequest(
        book_id=request.book_id,
        requester_id=current_user.id,
        status=models.RequestStatus.PENDING
    )
    db.add(db_request)
    db.commit()
    db.refresh(db_request)
    return db_request

@app.get("/requests/my", response_model=List[schemas.BookRequestResponse])
def read_my_requests(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    return db.query(models.BookRequest).filter(
        models.BookRequest.requester_id == current_user.id
    ).all()

@app.get("/requests/received", response_model=List[schemas.BookRequestResponse])
def read_received_requests(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    my_book_ids = db.query(models.Book.id).filter(
        models.Book.owner_id == current_user.id
    ).all()
    my_book_ids = [b[0] for b in my_book_ids]
    return db.query(models.BookRequest).filter(
        models.BookRequest.book_id.in_(my_book_ids)
    ).all()

# Новый эндпоинт: заявка по ID
@app.get("/requests/{request_id}", response_model=schemas.BookRequestResponse)
def read_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_request = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()
    if db_request is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    # Доступ: requester или owner книги
    db_book = db.query(models.Book).filter(models.Book.id == db_request.book_id).first()
    if db_request.requester_id != current_user.id and db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этой заявке")
    return db_request

@app.post("/requests/{request_id}/approve", response_model=schemas.BookRequestResponse)
def approve_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_request = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()
    if db_request is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    
    db_book = db.query(models.Book).filter(models.Book.id == db_request.book_id).first()
    if db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец книги может одобрить заявку")
    
    if db_request.status != models.RequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Заявка уже обработана")

    db_request.status = models.RequestStatus.APPROVED
    db_book.is_available = False
    db.commit()
    db.refresh(db_request)
    return db_request

@app.post("/requests/{request_id}/reject", response_model=schemas.BookRequestResponse)
def reject_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_request = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()
    if db_request is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    
    db_book = db.query(models.Book).filter(models.Book.id == db_request.book_id).first()
    if db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец книги может отклонить заявку")
    
    if db_request.status != models.RequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Заявка уже обработана")

    db_request.status = models.RequestStatus.REJECTED
    db.commit()
    db.refresh(db_request)
    return db_request

@app.post("/requests/{request_id}/return", response_model=schemas.BookRequestResponse)
def return_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_request = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()
    if db_request is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    
    db_book = db.query(models.Book).filter(models.Book.id == db_request.book_id).first()
    if db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец книги может отметить возврат")
    
    if db_request.status != models.RequestStatus.APPROVED:
        raise HTTPException(status_code=400, detail="Можно вернуть только одобренную заявку")

    db_request.status = models.RequestStatus.RETURNED
    db_book.is_available = True
    db.commit()
    db.refresh(db_request)
    return db_request