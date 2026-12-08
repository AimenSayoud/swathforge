"""Runtime settings for eo-cloud-atlas (PostGIS, S3/MinIO, STAC)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EO_ATLAS_", env_file=".env", extra="ignore")

    stac_api_url: str = "https://planetarycomputer.microsoft.com/api/stac/v1"
    database_url: str = ""  # Empty => in-memory Shapely spatial store (zero-Docker dev/CI)
    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "eo-cloud-atlas"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "eu-central-1"
    local_data_dir: str = "data/processed"
    cors_origins: str = "http://localhost:3000,http://localhost:5173"


settings = Settings()
