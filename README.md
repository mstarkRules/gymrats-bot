# gymrats-bot

Bot que transforma uma foto no Telegram em check-in no [GymRats](https://www.gymrats.app).

> **Projeto não oficial**, sem vínculo com o GymRats. Usa a API privada do app, que pode mudar ou
> bloquear o acesso sem aviso.
>
> Projeto pessoal e de estudo, sem fins comerciais. "GymRats" é marca dos seus donos. Quem usa o bot
> continua sujeito aos [termos do GymRats](https://www.gymrats.app/terms).

## Como usar

Mande a foto do treino e o check-in é publicado na hora. A legenda é opcional:

| Legenda | Resultado |
|---|---|
| *(vazia)* | Musculação, 60 min |
| `muay thai 45` | Muay Thai, 45 min |
| `corrida 30 5` | Corrida, 30 min, 5 km |
| `Treino com a galera`<br>`muay thai 45` | O mesmo, com título |
| `muay thai 45 #firma` | Publica no grupo "firma", em vez do padrão |

## Arquitetura

### Visão do sistema

```mermaid
flowchart TB
    user(["Usuário"]) <-->|"foto e legenda"| telegram["Telegram"]
    telegram <-->|"webhook com senha / respostas"| run

    subgraph gcp["Google Cloud"]
        secrets["Secret Manager<br/>chaves e senhas"] --> run["Cloud Run<br/>bot em FastAPI"]
        run <--> firestore[("Firestore<br/>usuários e tokens<br/>criptografados")]
        run --> logs["Cloud Logging<br/>uso com apelidos"]
    end

    run -->|"login, grupos, foto e check-in"| gymrats["GymRats<br/>API privada"]
```

### Um check-in, passo a passo

```mermaid
sequenceDiagram
    actor U as Usuário
    participant T as Telegram
    participant B as Bot (Cloud Run)
    participant F as Firestore
    participant G as GymRats

    U->>T: foto e legenda
    T->>B: webhook
    B->>B: confere a senha e lê a legenda
    B->>F: busca o usuário e reserva a foto
    Note over B,F: a reserva evita check-in duplicado
    B->>G: lista os grupos
    B->>T: baixa a foto
    B->>G: valida, envia a foto e publica
    B->>T: confirmação
    T->>U: ✅ check-in publicado
```

| Decisão | Motivo |
|---|---|
| Webhook em vez de polling | O servidor só liga quando chega mensagem |
| Cloud Run com 0 a 1 instância | Custo perto de zero e gasto limitado |
| Estado no Firestore | O servidor pode desligar no meio de um login sem perder nada |
| Token criptografado pela aplicação | Uma cópia do banco, sozinha, não dá acesso às contas |

### Código

O núcleo tem as regras e não conhece Telegram, GymRats nem banco. Ele fala com contratos
([`ports.py`](src/core/ports.py)), e os adaptadores os implementam.

```text
Telegram ──▶ adapters/telegram ──▶ core/service ──▶ adapters/gymrats ──▶ GymRats
                                        │
                                        └──▶ adapters/storage (SQLite ou Firestore)
```

| Pasta | Papel |
|---|---|
| `src/core` | Regras: login, legenda, grupos e check-in |
| `src/adapters` | Telegram, GymRats, criptografia e bancos |
| `src/bootstrap.py` | Escolhe os adaptadores conforme a configuração |
| `src/main.py` | Servidor com webhook (produção) |
| `src/polling.py` | Execução local, sem endereço público |

Para mudar uma peça:

- **Outro canal (ex.: WhatsApp):** crie um adaptador que monte `IncomingMessage` e implemente
  `Conversation`, e uma rota em `main.py`.
- **Outro banco:** implemente `UserRepository`, registre-o em `bootstrap.py` e inclua-o em
  `tests/integration/test_storage.py`.
- **Outra nuvem:** a aplicação é um container comum que escuta na porta `PORT`.

## Rodar localmente

Requer [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env            # preencha os valores
uv sync                         # instala o Python e as dependências
uv run python -m src.polling    # sobe o bot e mostra o link de convite
```

O modo local não funciona com um bot que já tenha webhook. Para desenvolver depois de publicar, crie
outro bot no @BotFather.

## Testes

```bash
uv run pytest                   # sem o emulador, os testes do Firestore são pulados
uv run ruff check src tests
uv run mypy
```

Para incluir o Firestore (requer Docker):

```bash
docker compose up -d firestore
FIRESTORE_EMULATOR_HOST=localhost:8080 uv run pytest
docker compose down
```

## Produção

O servidor precisa das variáveis de [`.env.example`](.env.example), com `STORAGE=firestore` e
`TELEGRAM_WEBHOOK_SECRET`. Depois de publicar, aponte o Telegram para ele:

```bash
uv run python -m src.scripts.set_webhook https://endereco-do-servidor
```

## Segurança e privacidade

- O acesso exige um link de convite. Trocar `INVITE_CODE` não remove quem já entrou.
- O token do GymRats é criptografado antes de ir para o banco. Quem tiver o banco **e** a
  `ENCRYPTION_KEY` consegue usá-lo, inclusive quem opera o bot.
- O bot não grava fotos, e-mails nem códigos de login.
- O token do GymRats vale 3 anos. O bot não o renova: quando ele é recusado, o bot o apaga e pede um
  novo login.
- Após 60 dias sem uso, o token é apagado: a limpeza roda sempre que o servidor inicia.
- `/dados` mostra ao usuário o que fica guardado.
- Os logs registram o uso com um apelido por pessoa, sem ID, nome nem texto das mensagens. E-mails e
  tokens que apareçam em um erro inesperado viram `[REDACTED]`.
- `/sair` apaga os dados do usuário. Se ele pediu código de login na última hora, ficam só o ID e o
  horário dos pedidos, para manter o limite de envios.

## Licença

[MIT](LICENSE)
