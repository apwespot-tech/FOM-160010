import os
import uuid
from fastapi import UploadFile, File
from fastapi.staticfiles import StaticFiles
from pathlib import Path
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

STATIC_DIR = Path(__file__).parent / "static" / "covers"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR.parent)), name="static")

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
    exclude_owner: Optional[bool] = Query(None, description="Исключить книги текущего пользователя"),
    db: Session = Depends(get_db),
    current_user: Optional[models.User] = Depends(get_current_user)
):
    query = db.query(models.Book)
    
    if exclude_owner and current_user:
        query = query.filter(models.Book.owner_id != current_user.id)
    
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (models.Book.title.ilike(search_term)) | 
            (models.Book.author.ilike(search_term))
        )
    
    if genre:
        genre_term = f"%{genre}%"
        query = query.filter(models.Book.genre.ilike(genre_term))
    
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
    
    if db_book.cover_url:
        filename = db_book.cover_url.split("/")[-1]
        filepath = STATIC_DIR / filename
        
        if filepath.exists():
            try:
                os.remove(filepath)
            except OSError as e:
                print(f"Warning: не удалось удалить файл {filepath}: {e}")
    
    db.delete(db_book)
    db.commit()
    return {"message": "Книга удалена"}

# --- Чат в заявках ---

@app.post("/requests/{request_id}/messages/", response_model=schemas.MessageResponse, status_code=201)
def send_message(
    request_id: int,
    message: schemas.MessageCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_request = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()
    if db_request is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")

    db_book = db.query(models.Book).filter(
        models.Book.id == db_request.book_id
    ).first()
    if db_request.requester_id != current_user.id and db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к чату этой заявки")

    db_message = models.Message(
        request_id=request_id,
        sender_id=current_user.id,
        text=message.text
    )
    db.add(db_message)
    db.commit()
    db.refresh(db_message)

    return {
        "id": db_message.id,
        "request_id": db_message.request_id,
        "sender_id": db_message.sender_id,
        "sender_username": current_user.username,
        "text": db_message.text,
        "created_at": db_message.created_at
    }

@app.get("/requests/{request_id}/messages/", response_model=List[schemas.MessageResponse])
def get_messages(
    request_id: int,
    after_id: int = Query(None, description="Получить сообщения после этого ID (для polling)"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Проверяем доступ
    db_request = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()
    if db_request is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    
    db_book = db.query(models.Book).filter(
        models.Book.id == db_request.book_id
    ).first()
    if db_request.requester_id != current_user.id and db_book.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к чату этой заявки")
    
    # Загружаем сообщения
    query = db.query(models.Message).filter(
        models.Message.request_id == request_id
    )
    if after_id is not None:
        query = query.filter(models.Message.id > after_id)
    
    messages = query.order_by(models.Message.created_at).all()
    
    # Добавляем username отправителя
    result = []
    for msg in messages:
        sender = db.query(models.User).filter(models.User.id == msg.sender_id).first()
        result.append({
            "id": msg.id,
            "request_id": msg.request_id,
            "sender_id": msg.sender_id,
            "sender_username": sender.username if sender else "Unknown",
            "text": msg.text,
            "created_at": msg.created_at
        })
    
    return result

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

    db_book.is_available = False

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

    db_book.is_available = True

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

#--- Уведомления ---

@app.get("/notifications/unread")
def get_unread_notifications(
    since: Optional[str] = Query(None, description="ISO datetime"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    from datetime import datetime as dt

    since_dt = None
    if since:
        try:
            since_dt = dt.fromisoformat(since.replace('Z', '+00:00'))
        except ValueError:
            since_dt = None

    # 1. Новые заявки на мои книги (pending)
    my_book_ids = [b[0] for b in db.query(models.Book.id).filter(
        models.Book.owner_id == current_user.id
    ).all()]

    new_requests_query = db.query(models.BookRequest).filter(
        models.BookRequest.book_id.in_(my_book_ids) if my_book_ids else False,
        models.BookRequest.status == models.RequestStatus.PENDING
    )
    if since_dt:
        new_requests_query = new_requests_query.filter(
            models.BookRequest.created_at > since_dt
        )
    new_requests = new_requests_query.count()

    # 2. Изменения статуса моих заявок
    status_changes_query = db.query(models.BookRequest).filter(
        models.BookRequest.requester_id == current_user.id,
        models.BookRequest.status.in_([
            models.RequestStatus.APPROVED,
            models.RequestStatus.REJECTED,
            models.RequestStatus.RETURNED
        ])
    )
    if since_dt:
        status_changes_query = status_changes_query.filter(
            models.BookRequest.updated_at > since_dt
        )
    status_changes = status_changes_query.count()

    # 3. Непрочитанные сообщения в чатах (по заявкам)
    my_request_ids = [r[0] for r in db.query(models.BookRequest.id).filter(
        models.BookRequest.requester_id == current_user.id
    ).all()]

    received_request_ids = []
    if my_book_ids:
        received_request_ids = [r[0] for r in db.query(models.BookRequest.id).filter(
            models.BookRequest.book_id.in_(my_book_ids)
        ).all()]

    all_my_request_ids = my_request_ids + received_request_ids

    # Возвращаем словарь: request_id -> количество новых сообщений
    unread_messages_by_request = {}
    if all_my_request_ids:
        messages = db.query(models.Message).filter(
            models.Message.request_id.in_(all_my_request_ids),
            models.Message.sender_id != current_user.id
        )
        if since_dt:
            messages = messages.filter(models.Message.created_at > since_dt)
        
        for msg in messages.all():
            if msg.request_id not in unread_messages_by_request:
                unread_messages_by_request[msg.request_id] = 0
            unread_messages_by_request[msg.request_id] += 1

    return {
        "new_requests": new_requests,
        "status_changes": status_changes,
        "unread_messages_by_request": unread_messages_by_request,
        "total": new_requests + status_changes + sum(unread_messages_by_request.values())
    }

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_FILE_SIZE = 5 * 1024 * 1024 

@app.post("/upload/cover/")
async def upload_cover(
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user)
):
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Допустимы только изображения: JPG, PNG, WEBP"
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Файл слишком большой (макс 5 МБ)")

    ext = ALLOWED_IMAGE_TYPES[file.content_type]
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = STATIC_DIR / filename

    with open(filepath, "wb") as f:
        f.write(content)

    return {"url": f"/static/covers/{filename}"}