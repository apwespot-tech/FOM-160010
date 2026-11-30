from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, get_member_event
from app.models import Event, User, WheelSpin
from app.schemas import WheelState
from app.wheel import (
    LEAD_SECONDS,
    build_state,
    create_spin,
    eliminated_ids,
    ensure_due_spin,
    get_movies,
    get_spins,
    spin_end,
    utcnow,
)

router = APIRouter(prefix="/events/{event_id}/wheel", tags=["wheel"])


def get_wheel_event(event: Event = Depends(get_member_event)) -> Event:
    if event.kind != "wheel":
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Это вечер с голосованием, колеса здесь нет"
        )
    return event


def get_wheel_owner_event(
    event: Event = Depends(get_wheel_event),
    current_user: User = Depends(get_current_user),
) -> Event:
    if event.owner_id != current_user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Управлять колесом может только организатор"
        )
    return event


@router.get("", response_model=WheelState)
def get_state(
    event: Event = Depends(get_wheel_event),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_due_spin(db, event)
    return build_state(db, event, current_user)


@router.post("/start", response_model=WheelState)
def start(
    instant: bool = Query(default=False),
    event: Event = Depends(get_wheel_owner_event),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_due_spin(db, event)
    if get_spins(db, event.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Колесо уже запускалось, сначала сбросьте его"
        )
    if len(get_movies(db, event.id)) < 2:
        raise HTTPException(status.HTTP_409_CONFLICT, "Нужно минимум 2 фильма")

    delay = LEAD_SECONDS if instant else max(event.countdown_seconds, LEAD_SECONDS)
    event.start_mode = "manual"
    event.spin_at = utcnow() + timedelta(seconds=delay)
    db.commit()
    return build_state(db, event, current_user)


@router.post("/cancel", response_model=WheelState)
def cancel(
    event: Event = Depends(get_wheel_owner_event),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_due_spin(db, event)
    if get_spins(db, event.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Вращение уже началось")
    event.spin_at = None
    db.commit()
    return build_state(db, event, current_user)


@router.post("/next", response_model=WheelState)
def next_round(
    event: Event = Depends(get_wheel_owner_event),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if event.wheel_mode != "elimination":
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Режим «на убывание» не включён"
        )
    now = utcnow()
    spins = get_spins(db, event.id)
    if not spins:
        raise HTTPException(status.HTTP_409_CONFLICT, "Сначала запустите колесо")
    last = spins[-1]
    if now < spin_end(last):
        raise HTTPException(status.HTTP_409_CONFLICT, "Колесо ещё крутится")

    gone = eliminated_ids(event, spins, now)
    remaining = [m for m in get_movies(db, event.id) if m.id not in gone]
    if len(remaining) < 2:
        raise HTTPException(status.HTTP_409_CONFLICT, "Фильм уже выбран")

    started_at = now + timedelta(seconds=LEAD_SECONDS)
    if not create_spin(db, event, started_at, remaining, last.round_no + 1):
        raise HTTPException(status.HTTP_409_CONFLICT, "Круг уже запущен")
    return build_state(db, event, current_user)


@router.post("/reset", response_model=WheelState)
def reset(
    event: Event = Depends(get_wheel_owner_event),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.execute(delete(WheelSpin).where(WheelSpin.event_id == event.id))
    event.spin_at = None
    db.commit()
    return build_state(db, event, current_user)