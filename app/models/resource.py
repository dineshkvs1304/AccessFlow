from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Resource(Base):
    __tablename__ = "resources"

    id: Mapped[int] = mapped_column(primary_key=True)

    resource_code: Mapped[str] = mapped_column(String(50), unique=True, index=True)

    name: Mapped[str] = mapped_column(String(150))

    environment: Mapped[str] = mapped_column(String(30))

    classification: Mapped[str] = mapped_column(String(30))

    owner_department: Mapped[str] = mapped_column(String(100))
