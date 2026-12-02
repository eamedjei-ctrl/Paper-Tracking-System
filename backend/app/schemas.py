"""Request bodies, validated by Pydantic. Ported from frontend/src/lib/ops.ts (the zod schema).

JSON keys are camelCase (as the frontend sends them); Python attributes are snake_case.
"""
from datetime import datetime
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel


class Model(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")


Id = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
Status = Literal["unread", "in_progress", "read", "revisit"]
Priority = Literal["low", "medium", "high"]
Short = Annotated[str, StringConstraints(max_length=1000)]


class Author(Model):
    given: Annotated[str, StringConstraints(max_length=200)]
    family: Annotated[str, StringConstraints(max_length=200)]


class Task(Model):
    id: Id
    text: Annotated[str, StringConstraints(max_length=500)]
    done: bool


Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class PaperFields(Model):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    authors: Annotated[list[Author], Field(max_length=500)]
    year: Annotated[int, Field(ge=1000, le=2100)] | None
    venue: Annotated[str, StringConstraints(max_length=500)]
    abstract: Annotated[str, StringConstraints(max_length=20000)]
    doi: Annotated[str, StringConstraints(max_length=200, pattern=r"^(10\.\S+)?$")]
    url: Annotated[str, StringConstraints(max_length=2000, pattern=r"^(https?://\S+)?$")]
    tags: Annotated[list[Tag], Field(max_length=50)]
    status: Status
    priority: Priority
    progress: Annotated[float, Field(ge=0, le=100)]
    summary: Annotated[str, StringConstraints(max_length=20000)]
    notes: Annotated[str, StringConstraints(max_length=200000)]
    takeaways: Annotated[list[Short], Field(max_length=100)]
    questions: Annotated[list[Short], Field(max_length=100)]
    tasks: Annotated[list[Task], Field(max_length=200)]
    metadata_source: Literal["manual", "crossref", "bibtex", "ris", "sample"]
    assigned_to: Annotated[str, StringConstraints(max_length=200)] | None = None


# Every field optional, for updates. Only the fields actually sent are applied (exclude_unset).
class PaperPatch(Model):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)] | None = None
    authors: Annotated[list[Author], Field(max_length=500)] | None = None
    year: Annotated[int, Field(ge=1000, le=2100)] | None = None
    venue: Annotated[str, StringConstraints(max_length=500)] | None = None
    abstract: Annotated[str, StringConstraints(max_length=20000)] | None = None
    doi: Annotated[str, StringConstraints(max_length=200, pattern=r"^(10\.\S+)?$")] | None = None
    url: Annotated[str, StringConstraints(max_length=2000, pattern=r"^(https?://\S+)?$")] | None = None
    tags: Annotated[list[Tag], Field(max_length=50)] | None = None
    status: Status | None = None
    priority: Priority | None = None
    progress: Annotated[float, Field(ge=0, le=100)] | None = None
    summary: Annotated[str, StringConstraints(max_length=20000)] | None = None
    notes: Annotated[str, StringConstraints(max_length=200000)] | None = None
    takeaways: Annotated[list[Short], Field(max_length=100)] | None = None
    questions: Annotated[list[Short], Field(max_length=100)] | None = None
    tasks: Annotated[list[Task], Field(max_length=200)] | None = None
    metadata_source: Literal["manual", "crossref", "bibtex", "ris", "sample"] | None = None
    assigned_to: Annotated[str, StringConstraints(max_length=200)] | None = None


class NewPaper(Model):
    id: Id
    data: PaperFields


# ---- one model per operation; the "type" field picks which ----

class PaperCreate(Model):
    type: Literal["paper.create"]
    id: Id
    data: PaperFields


class PaperImport(Model):
    type: Literal["paper.import"]
    items: Annotated[list[NewPaper], Field(max_length=2000)]
    source: Literal["bibtex", "ris"]


class PaperUpdate(Model):
    type: Literal["paper.update"]
    ids: Annotated[list[Id], Field(max_length=1000)]
    data: PaperPatch


class PaperDelete(Model):
    type: Literal["paper.delete"]
    ids: Annotated[list[Id], Field(max_length=1000)]


class CollectionData(Model):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[str, StringConstraints(max_length=2000)]
    color: Color
    goal: Annotated[int, Field(ge=1, le=1000)] | None
    shared: bool
    folder_id: Id | None = None


class CollectionUpsert(Model):
    type: Literal["collection.upsert"]
    id: Id
    data: CollectionData


class FolderData(Model):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    color: Color


class FolderUpsert(Model):
    type: Literal["folder.upsert"]
    id: Id
    data: FolderData


class FolderDelete(Model):
    type: Literal["folder.delete"]
    id: Id


class CollectionDelete(Model):
    type: Literal["collection.delete"]
    id: Id


class CollectionPapers(Model):
    type: Literal["collection.papers"]
    id: Id
    add: Annotated[list[Id], Field(max_length=1000)]
    remove: Annotated[list[Id], Field(max_length=1000)]


class ReminderData(Model):
    paper_id: Id | None
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    due: datetime
    done: bool


class ReminderUpsert(Model):
    type: Literal["reminder.upsert"]
    id: Id
    data: ReminderData


class ReminderDelete(Model):
    type: Literal["reminder.delete"]
    id: Id


class CommentCreate(Model):
    type: Literal["comment.create"]
    id: Id
    paper_id: Id
    collection_id: Id
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class InviteCreate(Model):
    type: Literal["invite.create"]
    collection_id: Id
    email: Annotated[str, StringConstraints(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    role: Literal["editor", "viewer"]


class InviteRespond(Model):
    type: Literal["invite.respond"]
    id: Id
    accept: bool


class ProfileData(Model):
    name: Annotated[str, StringConstraints(max_length=120)] | None = None
    role: Literal["student", "researcher", "lecturer", "team", "other"] | None = None
    interests: Annotated[list[Annotated[str, StringConstraints(max_length=80)]], Field(max_length=5)] | None = None
    onboarded: bool | None = None
    weekly_goal: Annotated[int, Field(ge=1, le=100)] | None = None
    theme: Literal["system", "light", "dark"] | None = None
    reduce_motion: bool | None = None
    notify_reminders: bool | None = None
    notify_comments: bool | None = None


class ProfileUpdate(Model):
    type: Literal["profile.update"]
    data: ProfileData


class ViewUpsert(Model):
    type: Literal["view.upsert"]
    id: Id
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    query: Annotated[str, StringConstraints(max_length=200)]
    filters: dict[str, Any]


class ViewDelete(Model):
    type: Literal["view.delete"]
    id: Id


Op = Annotated[
    Union[
        PaperCreate, PaperImport, PaperUpdate, PaperDelete, CollectionUpsert, FolderUpsert, FolderDelete,
        CollectionDelete, CollectionPapers, ReminderUpsert, ReminderDelete, CommentCreate, InviteCreate,
        InviteRespond, ProfileUpdate, ViewUpsert, ViewDelete,
    ],
    Field(discriminator="type"),
]


class OpsBody(Model):
    ops: Annotated[list[Op], Field(min_length=1, max_length=20)]


class BlockBody(Model):
    action: Literal["block", "unblock"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
