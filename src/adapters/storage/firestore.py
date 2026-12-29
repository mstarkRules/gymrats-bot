from datetime import UTC, datetime

from google.api_core.exceptions import Aborted, AlreadyExists
from google.api_core.retry import AsyncRetry, if_exception_type
from google.cloud.firestore import AsyncClient, AsyncDocumentReference, Increment
from google.cloud.firestore_v1.base_query import FieldFilter

from src.adapters.storage.serialization import user_from_dict, user_to_dict
from src.core.models import User

# Aborted é disputa pelo mesmo documento: nada foi gravado, então é seguro repetir.
RETRY_ON_CONTENTION = AsyncRetry(if_exception_type(Aborted), initial=0.1, maximum=1, timeout=15)


class FirestoreUserRepository:
    """users/{user_id} e, dentro de cada usuário, photos/{photo_id}. À parte, counters/{key}."""

    def __init__(self, client: AsyncClient) -> None:
        self._users = client.collection("users")
        self._counters = client.collection("counters")

    async def get(self, user_id: str) -> User | None:
        data = (await self._users.document(user_id).get()).to_dict()
        return user_from_dict(data) if data else None

    async def save(self, user: User) -> None:
        await self._users.document(user.id).set(user_to_dict(user))

    async def delete(self, user_id: str) -> None:
        # O Firestore não apaga subcoleções junto com o documento.
        async for photo in self._users.document(user_id).collection("photos").list_documents():
            await photo.delete()
        await self._users.document(user_id).delete()

    async def remove_idle_tokens(self, idle_since: datetime) -> int:
        removed = 0
        # As datas são textos ISO em UTC, então a ordem do texto é a do tempo.
        query = self._users.where(filter=FieldFilter("last_seen_at", "<", idle_since.isoformat()))
        async for user in query.stream():
            await user.reference.update({"encrypted_token": None, "last_seen_at": None})
            removed += 1
        return removed

    async def increment_counter(self, key: str) -> int:
        counter = self._counters.document(key)
        await counter.set({"total": Increment(1), "updated_at": datetime.now(UTC)}, merge=True)
        # Se houver somas simultâneas, pode ler um total maior: o limite só fica mais rígido.
        return int((await counter.get()).get("total"))

    async def remove_old_counters(self, unused_since: datetime) -> None:
        query = self._counters.where(filter=FieldFilter("updated_at", "<", unused_since))
        async for counter in query.stream():
            await counter.reference.delete()

    async def claim_photo(self, user_id: str, photo_id: str) -> bool:
        try:
            await self._photo(user_id, photo_id).create(
                {"claimed_at": datetime.now(UTC)}, retry=RETRY_ON_CONTENTION
            )
        except AlreadyExists:
            return False
        return True

    async def release_photo(self, user_id: str, photo_id: str) -> None:
        await self._photo(user_id, photo_id).delete()

    def _photo(self, user_id: str, photo_id: str) -> AsyncDocumentReference:
        return self._users.document(user_id).collection("photos").document(photo_id)
