"""Tira o bot do ar quando o gasto do mês atinge o orçamento.

O orçamento publica o gasto atual em um tópico do Pub/Sub várias vezes por dia. Ao atingir o limite,
esta função remove o acesso público do serviço. Nada é apagado, e o Cloud Run não cobra as chamadas
recusadas pelo controle de acesso.
"""

import base64
import json
import os
from typing import Any

import functions_framework
from google.cloud import run_v2

PUBLIC = "allUsers"
INVOKER = "roles/run.invoker"


@functions_framework.cloud_event
def handle_budget(event: Any) -> None:
    budget = json.loads(base64.b64decode(event.data["message"]["data"]))
    cost, limit = budget["costAmount"], budget["budgetAmount"]
    if cost < limit:
        print(f"Dentro do orçamento: {cost} de {limit}")
        return
    closed = close_service(run_v2.ServicesClient(), os.environ["SERVICE"])
    print(
        f"Orçamento atingido: {cost} de {limit}. " + ("Bot fora do ar." if closed else "Já não era público.")
    )


def close_service(client: Any, service: str) -> bool:
    """Devolve False se o serviço já não era público. Repetir é seguro: o aviso pode chegar em dobro."""
    policy = client.get_iam_policy(request={"resource": service})
    public = [b for b in policy.bindings if b.role == INVOKER and PUBLIC in b.members]
    for binding in public:
        binding.members.remove(PUBLIC)
        if not binding.members:
            policy.bindings.remove(binding)
    if public:
        # A política leva o etag da leitura: se alguém a mudou no meio, o Google recusa a gravação.
        client.set_iam_policy(request={"resource": service, "policy": policy})
    return bool(public)
