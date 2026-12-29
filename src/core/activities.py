"""Atividades do GymRats, tiradas de GET /api/platform_categories em 29/12/2026.

ID no GymRats -> nomes aceitos na legenda. O primeiro nome vira o título do check-in.
Acentos, maiúsculas, espaços e hífens não importam. Ficaram de fora os hábitos (leitura, comida etc.).
"""

CATALOG: dict[str, dict[int, list[str]]] = {
    "Força e funcional": {
        56: ["Musculação", "academia", "treino de força", "strength training"],
        53: ["Levantamento de peso", "LPO", "weight lifting"],
        49: ["Calistenia", "calisthenics"],
        30: ["Funcional", "treino funcional", "functional training"],
        111: ["CrossFit", "cross"],
        73: ["Cross training"],
        22: ["HIIT"],
        87: ["Circuito", "circuit training"],
        65: ["Bootcamp"],
        112: ["Hyrox", "corrida híbrida", "hybrid racing"],
        34: ["Ginástica", "gymnastics"],
        9: ["Core", "core training"],
        89: ["Abdominal", "abdominais", "abdominal exercises"],
    },
    "Corrida, caminhada e bike": {
        55: ["Corrida", "correr", "running"],
        3: ["Esteira", "treadmill"],
        1: ["Caminhada", "caminhar", "walking"],
        41: ["Trilha", "hiking"],
        50: ["Mochilão", "backpacking"],
        68: ["Ciclismo", "bike", "bicicleta", "pedal", "cycling"],
        60: ["Mountain bike", "MTB", "mountain biking"],
        4: ["Spinning"],
        85: ["Bicicleta ergométrica", "bike ergométrica", "stationary bike"],
    },
    "Cardio e dança": {
        86: ["Aparelho de cardio", "cardio", "cardio machine"],
        82: ["Cardio misto", "mixed cardio"],
        14: ["Elíptico", "transport", "elliptical"],
        45: ["Remo ergométrico", "row machine"],
        67: ["Escada", "stairs"],
        63: ["Simulador de escada", "stair climber"],
        2: ["Aeróbica", "aerobics"],
        21: ["Pular corda", "corda", "jump rope"],
        39: ["Hidroginástica", "water aerobics"],
        70: ["Dança", "dance"],
        35: ["Zumba"],
        96: ["Pole dance", "pole dancing"],
        18: ["Jogo fitness", "fitness gaming"],
    },
    "Lutas": {
        110: ["Muay Thai"],
        26: ["Boxe", "boxing"],
        61: ["Kickboxing"],
        106: ["Jiu-jitsu", "BJJ"],
        11: ["Luta livre", "luta olímpica", "wrestling"],
        7: ["Artes marciais", "luta", "judô", "karatê", "taekwondo", "capoeira", "MMA", "martial arts"],
        36: ["Tai chi"],
    },
    "Corpo e mente": {
        38: ["Yoga", "ioga"],
        69: ["Pilates"],
        13: ["Barre"],
        84: ["Meditação", "meditation"],
        31: ["Respiração", "breathwork"],
        8: ["Corpo e mente", "alongamento", "mind and body"],
    },
    "Esportes coletivos": {
        75: ["Futebol", "futsal", "society", "soccer"],
        94: ["Futevôlei", "footvolley"],
        80: ["Vôlei", "voleibol", "volleyball"],
        93: ["Vôlei de praia", "beach volleyball"],
        44: ["Basquete", "basketball"],
        103: ["Handebol", "handball"],
        25: ["Rugby"],
        77: ["Futebol americano", "football"],
        72: ["Futebol australiano", "australian football"],
        16: ["Beisebol", "baseball"],
        81: ["Softbol", "softball"],
        43: ["Críquete", "cricket"],
        10: ["Hóquei", "hóquei na grama", "field hockey"],
        40: ["Hóquei no gelo", "ice hockey"],
        28: ["Lacrosse"],
        15: ["Ultimate frisbee", "frisbee"],
        90: ["Esporte coletivo", "team sport"],
    },
    "Raquete": {
        5: ["Tênis", "tennis"],
        95: ["Beach tennis"],
        33: ["Padel"],
        71: ["Tênis de mesa", "pingue-pongue", "ping pong", "table tennis"],
        27: ["Badminton"],
        79: ["Squash"],
        74: ["Pickleball"],
        23: ["Raquetebol", "racquetball"],
        19: ["Paddleball"],
        92: ["Esporte de raquete", "frescobol", "racquet sport"],
    },
    "Água, neve e escalada": {
        46: ["Natação", "nadar", "swimming"],
        32: ["Polo aquático", "water polo"],
        48: ["Surfe", "surf", "surfing"],
        59: ["Remo", "rowing"],
        17: ["Caiaque", "kayaking"],
        42: ["Stand up paddle", "SUP", "paddle sports"],
        78: ["Mergulho", "diving"],
        64: ["Escalada", "climbing"],
        88: ["Escalada indoor", "indoor climbing"],
        6: ["Escalada em rocha", "rock climbing"],
        91: ["Boulder", "bouldering"],
        66: ["Esqui", "skiing"],
        76: ["Esqui cross country", "cross country skiing"],
        83: ["Snowboard", "snowboarding"],
        54: ["Esporte na neve", "snow sports"],
    },
    "Outros": {
        57: ["Patinação", "patins", "skating"],
        47: ["Skate", "skateboarding"],
        12: ["Golfe", "golf"],
        24: ["Disc golf"],
        51: ["Hipismo", "equestrian"],
        52: ["Cavalgada", "horseback riding"],
        108: ["Arco e flecha", "tiro com arco", "archery"],
        107: ["Boliche", "bowling"],
        58: ["Cadeira de rodas", "wheelchair"],
        62: ["Basquete em cadeira de rodas", "wheelchair basketball"],
        29: ["Esporte recreativo", "recreational sport"],
        20: ["Outro", "outra", "other"],
    },
}

# Atividades que aceitam distância em km depois dos minutos.
WITH_DISTANCE = {55, 3, 1, 41, 50, 68, 60, 4, 85}


def describe_catalog() -> str:
    return "\n\n".join(
        f"{category}\n" + ", ".join(names[0] for names in activities.values())
        for category, activities in CATALOG.items()
    )
