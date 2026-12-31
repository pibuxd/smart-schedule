from uuid import UUID

from ninja import Schema


class ErrorOut(Schema):
    """Every error response: a plain-language Polish message that can be shown to the person as is."""

    detail: str


class DeletedOut(Schema):
    """What an endpoint that deletes something restorable answers: the entry of the list "Usunięte" (docs/plan.md,
    section 87), so the screen can offer "Cofnij" at once. None when nothing was deleted or changed."""

    deletion_id: UUID | None
