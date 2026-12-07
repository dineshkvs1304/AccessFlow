from pydantic import BaseModel, ConfigDict


class ResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_code: str
    name: str
    environment: str
    classification: str
    owner_department: str
