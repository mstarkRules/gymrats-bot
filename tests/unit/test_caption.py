import pytest

from src.core.activities import CATALOG, describe_catalog
from src.core.caption import choose_group, normalize, parse_caption
from src.core.errors import InvalidCaptionError


@pytest.mark.parametrize(
    ("caption", "expected"),
    [
        ("", ("Musculação", 56, 60, None, None)),
        ("45", ("Musculação", 56, 45, None, None)),
        ("Muay thai", ("Muay Thai", 110, 60, None, None)),
        ("jiu jitsu 90", ("Jiu-jitsu", 106, 90, None, None)),
        ("corrida 30 5", ("Corrida", 55, 30, 5, None)),
        ("caminhada 30 2,5", ("Caminhada", 1, 30, 2.5, None)),
    ],
)
def test_shortcuts(caption, expected):
    workout, _ = parse_caption(caption)
    assert _fields(workout) == expected


@pytest.mark.parametrize(
    ("caption", "expected"),
    [
        ("Último treino do ano!", ("Último treino do ano!", 56, 60, None, None)),
        ("Muay thai com a galera", ("Muay thai com a galera", 110, 60, None, None)),
        ("Muay thai 🥊 45", ("Muay thai 🥊", 110, 45, None, None)),
        ("Outra segunda vencida", ("Outra segunda vencida", 56, 60, None, None)),
        ("Corrida 5 km", ("Corrida 5 km", 55, 60, None, None)),
        ("🔥🔥", ("🔥🔥", 56, 60, None, None)),
        ("Na chuva\nfoi difícil\ncorrida 30 5", ("Na chuva", 55, 30, 5, "foi difícil")),
        ("Dia bom\nmuito cansado", ("Dia bom", 56, 60, None, "muito cansado")),
    ],
)
def test_free_text(caption, expected):
    workout, _ = parse_caption(caption)
    assert _fields(workout) == expected


@pytest.mark.parametrize(
    "caption",
    ["muay thai 60 5", "corrida 30 5 2", "0", "1441", "45 3", "4.5", "caminhada 30 0", "corrida 30 201", "#"],
)
def test_invalid_captions(caption):
    with pytest.raises(InvalidCaptionError):
        parse_caption(caption)


def test_group_is_removed_from_title():
    workout, group_query = parse_caption("Treino bom #Firma\nmuay thai 45")
    assert (workout.title, group_query) == ("Treino bom", "firma")


def test_choose_group_prefers_exact_name():
    groups = {1: "Gym", 2: "Gym test"}
    assert choose_group(groups, "gym", None) == 1
    assert choose_group(groups, "test", None) == 2
    assert choose_group(groups, None, 2) == 2


@pytest.mark.parametrize(("query", "default"), [(None, None), (None, 9), ("x", 1), ("gy", 1)])
def test_choose_group_refuses_doubt(query, default):
    with pytest.raises(InvalidCaptionError):
        choose_group({1: "Gym", 2: "Gym test"}, query, default)


def test_catalog_has_no_duplicates_and_fits_one_message():
    ids = [activity_id for activities in CATALOG.values() for activity_id in activities]
    names = [normalize(n) for activities in CATALOG.values() for names in activities.values() for n in names]
    assert len(ids) == len(set(ids))
    assert len(names) == len(set(names))
    assert len(describe_catalog()) < 4096  # limite de uma mensagem do Telegram


def _fields(workout):
    return workout.title, workout.activity_id, workout.minutes, workout.distance_km, workout.description
