"""Textos mostrados ao usuário."""

WELCOME = "Oi! Eu publico seus treinos no GymRats. Para começar, toque em /login"

NOT_INVITED = "Este bot é só para convidados. Peça o link de convite."

CHOOSE_GROUP_FIRST = "Falta escolher o seu grupo: toque em /grupo"

LOGIN_FIRST = "Primeiro entre na sua conta com /login."

HOW_TO_USE = """📸 Mande a foto do treino e pronto: o check-in é publicado na hora.

Se quiser, escreva na legenda a atividade e os minutos:
muay thai 45

Sem legenda, vai como musculação, 60 min.

Título, distância e outras opções: /ajuda"""

HELP = """Exemplos de legenda:

▪️ Só atividade e minutos
muay thai 45

▪️ Com distância em km
corrida 30 5

▪️ Com título (na linha de cima)
Treino com a galera
muay thai 45

▪️ Em outro grupo
muay thai 45 #firma

/atividades – ver todas as atividades
/grupo – trocar o grupo padrão
/login – entrar em outra conta
/sair – apagar seus dados daqui"""

LOGIN_WARNING = """Este bot não é oficial: usa a API do app do GymRats, que pode mudar ou bloquear o acesso. \
Eu guardo o acesso à sua conta de forma criptografada, e quem opera o bot tem como usá-lo. \
Só continue se confiar nessa pessoa.

Qual é o e-mail da sua conta GymRats? (/cancelar para desistir)"""

SIGNED_OUT = (
    "Apaguei seus dados deste bot. Para voltar, use o link de convite. "
    "Suas mensagens e os check-ins publicados continuam onde estão."
)

UNEXPECTED_ERROR = "❌ Algo deu errado aqui. Se era um check-in, confira no app antes de tentar de novo."
