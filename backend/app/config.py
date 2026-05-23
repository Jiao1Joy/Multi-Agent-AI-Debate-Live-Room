import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # LLM
    llm_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
    llm_model: str = os.getenv("LLM_MODEL", "deepseek-chat")

    # Database
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/debate_arena",
    )
    sync_database_url: str = os.getenv(
        "SYNC_DATABASE_URL",
        "postgresql+psycopg2://postgres:postgres@localhost:5432/debate_arena",
    )

    # ChromaDB
    chroma_persist_dir: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_data")

    # Embedding
    embedding_base_url: str = os.getenv("EMBEDDING_BASE_URL", "http://localhost:11434/v1")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")

    # Server
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))

    # Hot Topics
    hot_topics_interval_minutes: int = int(os.getenv("HOT_TOPICS_INTERVAL", "30"))


settings = Settings()
