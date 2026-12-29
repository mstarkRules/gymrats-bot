"""Interpreta a legenda da foto, que é livre.

- Atalho: "45", "muay thai 60", "corrida 30 5" (atividade, minutos e km).
- Texto livre: a primeira linha vira o título, e as outras, a descrição.
- Os dois: texto livre e, na última linha, o atalho.
- "#firma" em qualquer lugar escolhe o grupo.
"""

import re
import unicodedata
from typing import NamedTuple

from src.core.activities import CATALOG, WITH_DISTANCE
from src.core.errors import InvalidCaptionError
from src.core.models import Workout

DEFAULT_MINUTES = 60
MAX_MINUTES = 24 * 60
MAX_DISTANCE_KM = 200
MAX_ACTIVITY_WORDS = 6
OTHER_ACTIVITY_ID = 20


class Activity(NamedTuple):
    id: int
    name: str


class Shortcut(NamedTuple):
    title: str
    activity: Activity
    numbers: list[float]


def normalize(text: str) -> str:
    without_accents = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return "".join(char for char in without_accents.lower() if char.isalnum())


ACTIVITIES = {
    normalize(name): Activity(activity_id, names[0])
    for activities in CATALOG.values()
    for activity_id, names in activities.items()
    for name in names
}
DEFAULT_ACTIVITY = ACTIVITIES["musculacao"]


def parse_caption(caption: str) -> tuple[Workout, str | None]:
    """Devolve o treino e o grupo pedido com #, se houver."""
    lines, group_query = _extract_group(caption)
    shortcut = _parse_shortcut(lines[-1] if lines else "")
    if shortcut:
        title, activity, numbers = shortcut
        lines = lines[:-1]
    else:
        title, activity, numbers = lines[0], _leading_activity(lines[0]), []
    if lines:
        title = lines[0]

    minutes, distance_km = _parse_numbers(activity, numbers)
    description = "\n".join(lines[1:]) or None
    return Workout(title, activity.id, activity.name, minutes, distance_km, description), group_query


def choose_group(groups: dict[int, str], query: str | None, default_id: int | None) -> int:
    if query is None:
        if default_id is not None and default_id in groups:
            return default_id
        raise InvalidCaptionError("Escolha o grupo padrão com /grupo e mande a foto de novo.")
    exact = [group_id for group_id, name in groups.items() if normalize(name) == query]
    matches = exact or [group_id for group_id, name in groups.items() if query in normalize(name)]
    if len(matches) != 1:
        reason = "Mais de um grupo combina" if matches else "Nenhum grupo combina"
        names = ", ".join(groups.values()) or "nenhum"
        raise InvalidCaptionError(f"{reason} com #{query}. Seus grupos: {names}.")
    return matches[0]


def _extract_group(caption: str) -> tuple[list[str], str | None]:
    lines: list[str] = []
    group_query = None
    for line in caption.splitlines():
        words = []
        for word in line.split():
            if not word.startswith("#"):
                words.append(word)
                continue
            group_query = normalize(word)
            if not group_query:
                raise InvalidCaptionError("Escreva o nome do grupo depois do #.")
        if words:
            lines.append(" ".join(words))
    return lines, group_query


def _parse_shortcut(line: str) -> Shortcut | None:
    """None se a linha tiver algo além de atividade e números."""
    words = line.split()
    numbers: list[float] = []
    while words and re.fullmatch(r"[0-9]+([.,][0-9]+)?", words[-1]):
        numbers.insert(0, float(words.pop().replace(",", ".")))
    name = " ".join(words)
    activity = ACTIVITIES.get(normalize(name)) if name else DEFAULT_ACTIVITY
    if activity is None:
        return None
    has_emoji = any(unicodedata.category(char) == "So" for char in name)
    return Shortcut(name if has_emoji else activity.name, activity, numbers)


def _leading_activity(text: str) -> Activity:
    """ "Muay thai com a galera" -> Muay Thai. Sem atividade no começo, usa a padrão."""
    words = [word for word in map(normalize, text.split()) if word]
    for size in range(min(len(words), MAX_ACTIVITY_WORDS), 0, -1):
        activity = ACTIVITIES.get("".join(words[:size]))
        if activity and activity.id != OTHER_ACTIVITY_ID:  # "Outra segunda-feira" não é atividade
            return activity
    return DEFAULT_ACTIVITY


def _parse_numbers(activity: Activity, numbers: list[float]) -> tuple[int, float | None]:
    if len(numbers) > 1 and activity.id not in WITH_DISTANCE:
        raise InvalidCaptionError(f"Para {activity.name}, use só os minutos.")
    if len(numbers) > 2:
        raise InvalidCaptionError("Use só minutos e km. Ex.: corrida 30 5")
    minutes = numbers[0] if numbers else DEFAULT_MINUTES
    if not 1 <= minutes <= MAX_MINUTES or minutes != int(minutes):
        raise InvalidCaptionError(f"Os minutos devem ser um número inteiro de 1 a {MAX_MINUTES}.")
    distance_km = numbers[1] if len(numbers) == 2 else None
    if distance_km is not None and not 0 < distance_km <= MAX_DISTANCE_KM:
        raise InvalidCaptionError(f"A distância deve ficar entre 0 e {MAX_DISTANCE_KM} km.")
    return int(minutes), distance_km
