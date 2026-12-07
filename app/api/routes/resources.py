from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.models.resource import Resource
from app.schemas.resource import ResourceResponse
from app.security.dependencies import CurrentEmployee, Database

router = APIRouter(
    prefix="/resources",
    tags=["Resources"],
)


@router.get("", response_model=list[ResourceResponse])
def list_resources(
    db: Database,
    actor: CurrentEmployee,
) -> list[Resource]:
    return list(db.scalars(select(Resource).order_by(Resource.id)).all())


@router.get("/{resource_id}", response_model=ResourceResponse)
def get_resource(
    resource_id: int,
    db: Database,
    actor: CurrentEmployee,
) -> Resource:
    resource = db.get(Resource, resource_id)

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail="Resource not found.",
        )

    return resource
