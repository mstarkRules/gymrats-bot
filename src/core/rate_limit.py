import time
from collections import Counter
from collections.abc import Callable

WINDOW_SECONDS = 60


class RateLimiter:
    """Conta as mensagens de cada usuário por minuto.

    Fica na memória, sem custo de banco: o serviço roda em uma instância só. Com mais de uma,
    cada instância teria a própria contagem.
    """

    def __init__(self, limit: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._limit = limit
        self._clock = clock
        self._window_start = clock()
        self._counts: Counter[str] = Counter()

    def excess(self, user_id: str) -> int:
        """Registra uma mensagem e devolve quantas passaram do limite (0 = pode seguir)."""
        now = self._clock()
        if now - self._window_start >= WINDOW_SECONDS:
            self._window_start = now
            self._counts.clear()  # também impede que a memória cresça sem fim
        self._counts[user_id] += 1
        return max(0, self._counts[user_id] - self._limit)
