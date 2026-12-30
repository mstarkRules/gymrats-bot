# Desligamento por orçamento

Tira o bot do ar quando o gasto do mês atinge o orçamento. Nada é apagado.

```text
Orçamento ──▶ Pub/Sub (budget-alerts) ──▶ função budget-guard ──▶ remove o acesso público do Cloud Run
```

O Google pode levar horas para contabilizar o gasto, então o total pode passar um pouco do limite.

## Testes

```bash
uv run --no-project --isolated --python 3.13 --with-requirements infra/budget_guard/requirements.txt \
  --with pytest python -m pytest -c /dev/null --rootdir infra/budget_guard infra/budget_guard
```

## Instalação

```bash
PROJECT=gymrats-check-bot
REGION=us-central1
GUARD=budget-guard@$PROJECT.iam.gserviceaccount.com

# 1. Serviços usados pela função
gcloud services enable cloudfunctions.googleapis.com eventarc.googleapis.com pubsub.googleapis.com \
  --project=$PROJECT

# 2. Tópico que recebe os avisos do orçamento
gcloud pubsub topics create budget-alerts --project=$PROJECT

# 3. Conta própria, que só pode mudar o acesso do serviço do bot
gcloud iam service-accounts create budget-guard --project=$PROJECT
gcloud iam roles create runAccessManager --project=$PROJECT --title="Cloud Run access manager" \
  --permissions=run.services.getIamPolicy,run.services.setIamPolicy
gcloud run services add-iam-policy-binding gymrats-bot --region=$REGION --project=$PROJECT \
  --member=serviceAccount:$GUARD --role=projects/$PROJECT/roles/runAccessManager

# 4. A função
gcloud functions deploy budget-guard --gen2 --runtime=python313 --region=$REGION --project=$PROJECT \
  --source=infra/budget_guard --entry-point=handle_budget --trigger-topic=budget-alerts \
  --service-account=$GUARD --trigger-service-account=$GUARD --max-instances=1 --memory=256Mi \
  --set-env-vars=SERVICE=projects/$PROJECT/locations/$REGION/services/gymrats-bot
gcloud run services add-iam-policy-binding budget-guard --region=$REGION --project=$PROJECT \
  --member=serviceAccount:$GUARD --role=roles/run.invoker

# 5. Liga o orçamento ao tópico
gcloud billing budgets update BUDGET_ID --billing-account=BILLING_ACCOUNT_ID \
  --notifications-rule-pubsub-topic=projects/$PROJECT/topics/budget-alerts
```

## Conferir sem desligar o bot

```bash
gcloud pubsub topics publish budget-alerts --project=$PROJECT \
  --message='{"costAmount": 1, "budgetAmount": 50}'
gcloud functions logs read budget-guard --gen2 --region=$REGION --project=$PROJECT --limit=5
```

O log deve mostrar "Dentro do orçamento: 1 de 50".

## Religar o bot

Se o gasto do mês ainda estiver acima do orçamento, aumente o orçamento antes. Senão, o próximo aviso
desliga o bot de novo.

```bash
gcloud run services add-iam-policy-binding gymrats-bot --region=$REGION --project=$PROJECT \
  --member=allUsers --role=roles/run.invoker
```
