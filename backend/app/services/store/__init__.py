from app.core.config import Settings
from app.services.store.base import Store
from app.services.store.sqlite import SqliteStore
from app.services.store.supabase import SupabaseStore


def build_store(settings: Settings) -> Store:
    """Supabase when configured, otherwise a local SQLite file."""
    if settings.supabase_url and settings.supabase_service_role_key:
        return SupabaseStore(settings)
    return SqliteStore(settings.sqlite_path)


__all__ = ["Store", "SqliteStore", "SupabaseStore", "build_store"]
