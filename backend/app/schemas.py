import re
from datetime import datetime, timezone
from typing import Annotated, List, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, computed_field

from .permissions import permissions_for
from .timeutil import aware, utcnow

Severity = Literal["P1", "P2", "P3", "P4"]
Status = Literal["open", "acknowledged", "in_progress", "resolved", "closed"]
RoleName = Literal["admin", "engineer", "viewer"]

_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s.]{2,}$")


def _email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 200 or not _EMAIL.match(value):
        raise ValueError("Enter a valid email address.")
    return value


def _name(value: str) -> str:
    value = " ".join(value.split())
    if not 1 <= len(value) <= 100:
        raise ValueError("Name must be between 1 and 100 characters.")
    return value


def _text(value: str) -> str:
    return value.strip()


Email = Annotated[str, AfterValidator(_email)]
Name = Annotated[str, Field(max_length=200), AfterValidator(_name)]
LoginEmail = Annotated[str, Field(max_length=254), AfterValidator(lambda v: v.strip().lower())]
Secret = Annotated[str, Field(min_length=1, max_length=128)]


# ---------- users / auth ----------
class PublicUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class MeOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    must_change_password: bool
    permissions: List[str]

    @classmethod
    def from_user(cls, user) -> "MeOut":
        return cls(
            id=user.id,
            name=user.name,
            email=user.email,
            role=user.role,
            must_change_password=user.must_change_password,
            permissions=sorted(permissions_for(user.role)),
        )


class AuthOut(BaseModel):
    user: MeOut
    csrf_token: str


class LoginIn(BaseModel):
    email: LoginEmail
    password: Secret


class ChangePasswordIn(BaseModel):
    current_password: Secret
    new_password: Secret


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    is_active: bool
    must_change_password: bool
    has_password: bool = False
    last_login_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    locked_until: Optional[datetime] = None

    @computed_field
    @property
    def locked(self) -> bool:
        return bool(self.locked_until and aware(self.locked_until) > utcnow())


class AdminUserCreate(BaseModel):
    name: Name
    email: Email
    role: RoleName = "engineer"
    password: Secret


class AdminUserUpdate(BaseModel):
    name: Optional[Name] = None
    role: Optional[RoleName] = None
    is_active: Optional[bool] = None


class PasswordReset(BaseModel):
    password: Secret


# ---------- incidents ----------
class IncidentCreate(BaseModel):
    title: Annotated[str, Field(min_length=3, max_length=200), AfterValidator(_text)]
    description: Annotated[str, Field(max_length=5000)] = ""
    severity: Severity = "P3"
    assignee_id: Optional[int] = Field(default=None, ge=1)


class IncidentUpdate(BaseModel):
    title: Optional[Annotated[str, Field(min_length=3, max_length=200), AfterValidator(_text)]] = None
    description: Optional[Annotated[str, Field(max_length=5000)]] = None
    assignee_id: Optional[int] = Field(default=None, ge=1)  # explicit null => unassign


class Transition(BaseModel):
    to: Status


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    severity: str
    status: str
    assignee: Optional[PublicUser]
    created_by: Optional[PublicUser] = None
    created_at: datetime
    sla_due_at: datetime
    resolved_at: Optional[datetime]

    @computed_field
    @property
    def sla_breached(self) -> bool:
        end = aware(self.resolved_at) or datetime.now(timezone.utc)
        return end > aware(self.sla_due_at)


class IncidentPage(BaseModel):
    items: List[IncidentOut]
    total: int
    limit: int
    offset: int


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    kind: str
    detail: str
    created_at: datetime
    actor: Optional[PublicUser] = None
