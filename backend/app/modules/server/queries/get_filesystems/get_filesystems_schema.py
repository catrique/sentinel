from pydantic import BaseModel, Field


class FilesystemMetrics(BaseModel):
    device: str
    mountpoint: str
    filesystem_type: str
    total_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)
    free_bytes: int = Field(ge=0)
    percent: float = Field(ge=0, le=100)
