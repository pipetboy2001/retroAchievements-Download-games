"""
Tests sobre /api/games (api/index.py): filtros de game_type/set_type/
has_achievements y sus facets. Usa el dataset real -- build_games_index() no
sale a la red, no hace falta mockear nada.
"""

import api.index as api_module


def _get(**params):
    return api_module.app.test_client().get("/api/games", query_string=params)


def test_game_types_facet_includes_hack_and_homebrew_with_counts():
    body = _get(page_size=10).get_json()
    game_types = {f["name"]: f["count"] for f in body["game_types"]}
    assert game_types.get("hack", 0) > 0
    assert game_types.get("homebrew", 0) > 0
    assert game_types.get("oficial", 0) > 0


def test_set_types_facet_has_principal_and_subset():
    body = _get(page_size=10).get_json()
    set_types = {f["name"]: f["count"] for f in body["set_types"]}
    assert set_types.get("principal", 0) > 0
    assert set_types.get("subset", 0) > 0


def test_game_type_filter_only_returns_matching_games():
    body = _get(game_type="hack", page_size=400).get_json()
    assert body["total"] > 0
    assert all(g["game_type"] == "hack" for g in body["items"])


def test_set_type_filter_only_returns_matching_games():
    body = _get(set_type="subset", page_size=400).get_json()
    assert body["total"] > 0
    assert all(g["set_type"] == "subset" for g in body["items"])


def test_has_achievements_filter_yes_excludes_zero_and_null():
    body = _get(has_achievements="yes", page_size=400).get_json()
    assert body["total"] > 0
    assert all((g["achievements"] or 0) > 0 for g in body["items"])


def test_has_achievements_filter_no_only_zero_or_null():
    body = _get(has_achievements="no", page_size=400).get_json()
    assert body["total"] > 0
    assert all(not (g["achievements"] or 0) > 0 for g in body["items"])


def test_facets_stay_global_even_with_other_filters_active():
    # Mismo comportamiento que "consoles" hoy: los facets no se achican cuando
    # hay otro filtro activo.
    baseline = _get(page_size=1).get_json()["game_types"]
    filtered = _get(set_type="subset", page_size=1).get_json()["game_types"]
    assert baseline == filtered
