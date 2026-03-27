from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    openai_api_key: str = Field(alias="OPENAI_API_KEY")
    model_name: str = Field(default="gpt-4o-mini", alias="MODEL_NAME")
    embedding_model: str = Field(default="text-embedding-3-small", alias="EMBEDDING_MODEL")
    data_dir: str = Field(default="./data", alias="DATA_DIR")
    top_k: int = Field(default=4, alias="TOP_K")
    chunk_size: int = Field(default=1200, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=200, alias="CHUNK_OVERLAP")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def papers_dir(self) -> Path:
        return Path(self.data_dir) / "papers"

    @property
    def vectorstores_dir(self) -> Path:
        return Path(self.data_dir) / "vectorstores"

    @property
    def metadata_dir(self) -> Path:
        return Path(self.data_dir) / "metadata"

    @property
    def presentations_dir(self) -> Path:
        return Path(self.data_dir) / "presentations"


settings = Settings()