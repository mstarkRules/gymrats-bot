"""Textos mostrados ao usuário."""

# Ações rápidas, sempre visíveis: texto do botão -> comando.
MENU = {
    "❓ Ajuda": "ajuda",
    "🏋️ Atividades": "atividades",
    "👥 Trocar grupo": "grupo",
    "👤 Minha conta": "conta",
    "🔒 Privacidade": "dados",
}

# Abre o app em quem já o tem; nos outros, leva à página para baixar.
APP_URL = "https://share.gymrats.app/download"

WELCOME = f"""👋 Oi! Sou um bot que se conecta ao seu GymRats: você manda a foto do treino aqui e eu publico \
o check-in no grupo que você escolher.

Fui feito para quem tem preguiça de abrir o app todo dia, igual ao meu autor. 😅

🔒 Só guardo o necessário para publicar, com o acesso à sua conta criptografado. \
Fotos, e-mail e senha, não.

Para começar, toque em /login
Mais informações: toque em ❓ Ajuda

Ainda não tem conta no GymRats? Crie pelo app: {APP_URL}"""

NOT_INVITED = "No momento, o bot só aceita novos usuários com link de convite."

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

Atividades, grupo, conta e privacidade: use os botões abaixo.

🔒 Se você ficar 60 dias sem usar o bot, apago o acesso à sua conta. Para voltar, é só entrar de novo.

⚠️ Bot não oficial: o GymRats pode mudar ou bloquear o acesso a qualquer momento.

☕ Sugestões, bugs ou para me pagar um café: https://mpamorim.dev.br"""

ASK_EMAIL = """Qual é o e-mail da sua conta GymRats? Você vai receber um código, sem precisar de senha.

Bot não oficial. O que eu guardo: /dados
Para desistir: /cancelar"""

MY_DATA = """🔒 O que eu guardo
▪️ O acesso à sua conta GymRats, criptografado (apago após 60 dias sem uso)
▪️ Seu ID do Telegram e o grupo escolhido
▪️ Um identificador de cada foto enviada, para não repetir check-in
▪️ O horário dos últimos pedidos de código e uma marca irreversível do e-mail, para evitar abuso
▪️ O dia em que você usou o bot pela última vez

Não guardo fotos, e-mail, senha nem códigos.

Uso o acesso só para ver sua conta e seus grupos e publicar os treinos que você manda. O bot não é oficial.

🔍 Para auditar o código ou contribuir: https://github.com/mstarkRules/gymrats-bot

/sair – apagar meus dados
/login – entrar em outra conta"""

SIGNED_OUT = (
    "Apaguei seus dados deste bot. Para voltar, mande /start. "
    "Suas mensagens e os check-ins publicados continuam onde estão."
)

CODE_LIMIT = "Limite diário de códigos atingido. Tente de novo amanhã."

CHECKIN_LIMIT = "Você chegou ao limite de check-ins de hoje. Tente de novo amanhã."

TOO_MANY_MESSAGES = "Muitas mensagens seguidas. Espere um minuto e tente de novo."

UNEXPECTED_ERROR = "❌ Algo deu errado aqui. Se era um check-in, confira no app antes de tentar de novo."
