from datetime import datetime, timezone
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)


class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Пароль слишком длинный")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    event_date: datetime
    kind: Literal["vote", "wheel"] = "vote"
    movie_limit: int = Field(default=3, ge=1, le=20)
    spin_seconds: Literal[5, 10, 20, 30] = 10
    countdown_seconds: Literal[0, 10, 30, 60] = 0
    wheel_mode: Literal["classic", "elimination"] = "classic"
    start_mode: Literal["manual", "idle", "scheduled"] = "manual"
    idle_minutes: int = Field(default=10, ge=1, le=240)
    scheduled_at: datetime | None = None

    @model_validator(mode="after")
    def check_schedule(self):
        if (
            self.kind == "wheel"
            and self.start_mode == "scheduled"
            and self.scheduled_at is None
        ):
            raise ValueError("Укажите время запуска колеса")
        return self


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    event_date: datetime
    invite_code: str
    owner_id: int
    kind: str = "vote"
    movie_limit: int = 3
    spin_seconds: int = 10
    countdown_seconds: int = 0
    wheel_mode: str = "classic"
    start_mode: str = "manual"
    idle_minutes: int = 10
    spin_at: datetime | None = None

    @field_serializer("spin_at")
    def spin_at_as_utc(self, value: datetime | None):
        return value.replace(tzinfo=timezone.utc) if value else None
    participants_count: int = 0


class EventDetail(EventOut):
    participants: list[UserOut] = []



class MovieCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    genre: str = Field(min_length=1, max_length=50)
    poster_url: str | None = Field(default=None, max_length=500)

    @field_validator("poster_url")
    @classmethod
    def poster_is_http(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("Ссылка должна начинаться с http:// или https://")
        return value or None


class MovieOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    title: str
    genre: str
    poster_url: str | None
    added_by: int


class VoteCreate(BaseModel):
    movie_id: int


class VoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    movie_id: int
    user_id: int


class MovieResult(MovieOut):
    votes: int


class ResultsOut(BaseModel):
    total_votes: int
    my_vote_movie_id: int | None
    winner: MovieResult | None
    tie: bool
    movies: list[MovieResult]


class EventUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    event_date: datetime | None = None


class WheelMovie(BaseModel):
    id: int
    title: str
    genre: str
    poster_url: str | None
    added_by: int
    eliminated: bool


class WheelSpinOut(BaseModel):
    round_no: int
    movie_id: int
    sectors: list[int]
    started_at: datetime
    duration_ms: int
    turns: int
    sector_offset: float


class WheelState(BaseModel):
    server_time: datetime
    phase: Literal["collecting", "countdown", "spinning", "between", "finished"]
    countdown_to: datetime | None
    spin_at: datetime | None
    movies: list[WheelMovie]
    spins: list[WheelSpinOut]
    winner_id: int | None
    locked: bool
    can_add: bool
    my_count: int
    limit: int | None

