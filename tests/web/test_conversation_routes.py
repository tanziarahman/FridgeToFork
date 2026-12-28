"""End-to-end HTTP tests for conversations, chat modes, preferences, relaxation, recipes, and export."""

from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import register_and_verify


def _create_conversation(client: TestClient, title: str = "Weeknight dinner") -> dict:
    created = client.post("/api/conversations", json={"title": title})
    assert created.status_code == 200, created.text
    payload = created.json()
    assert payload["conversation"]["title"] == title
    assert payload["preferences"]["diet"] == "any"
    assert payload["preferences"]["revision"] == 0
    assert payload["messages"] == []
    return payload["conversation"]


def test_conversation_lifecycle_history_restore_and_export(authed_client):
    client = authed_client
    conv = _create_conversation(client, "Pantry soup")
    cid = conv["conversation_id"]

    listed = client.get("/api/conversations")
    assert listed.status_code == 200
    assert [item["conversation_id"] for item in listed.json()["conversations"]] == [cid]

    sent = client.post(
        f"/api/conversations/{cid}/messages",
        json={
            "mode": "free",
            "text": "I have tomato and onion",
            "expected_preference_revision": 0,
            "idempotency_key": "turn-free-1",
        },
    )
    assert sent.status_code == 200, sent.text
    data = sent.json()
    assert data["reply"]["status"] == "SUCCESS"
    assert data["reply"]["path"] == "ingredients"
    query_id = data["reply"]["query_id"]
    assert query_id
    assert data["results"] is not None
    local_cards = data["results"]["local_cards"]
    assert any(card["title"] == "Tomato Soup" for card in local_cards)

    loaded = client.get(f"/api/conversations/{cid}")
    assert loaded.status_code == 200
    messages = loaded.json()["messages"]
    assert [msg["role"] for msg in messages] == ["user", "assistant"]
    assert messages[0]["content"] == "I have tomato and onion"
    assert messages[1]["metadata"]["query_id"] == query_id

    reopened_query = client.get(f"/api/conversations/{cid}/queries/{query_id}")
    assert reopened_query.status_code == 200
    assert any(
        card["title"] == "Tomato Soup"
        for card in reopened_query.json()["results"]["local_cards"]
    )

    exported_one = client.get(f"/api/export?conversation_id={cid}")
    assert exported_one.status_code == 200
    export_payload = exported_one.json()
    assert len(export_payload["conversations"]) == 1
    assert export_payload["conversations"][0]["conversation_id"] == cid
    assert len(export_payload["conversations"][0]["messages"]) == 2

    exported_all = client.get("/api/export")
    assert exported_all.status_code == 200
    assert len(exported_all.json()["conversations"]) == 1

    bad_delete = client.request(
        "DELETE", f"/api/conversations/{cid}", json={"confirm": False}
    )
    assert bad_delete.status_code == 400

    deleted = client.request(
        "DELETE", f"/api/conversations/{cid}", json={"confirm": True}
    )
    assert deleted.status_code == 200
    assert deleted.json()["result"]["deleted"] is True
    assert client.get(f"/api/conversations/{cid}").status_code == 404


def test_typed_ingredients_dish_recipe_detail_and_substitution(authed_client):
    client = authed_client
    conv = _create_conversation(client, "Tomato soup check")
    cid = conv["conversation_id"]

    ing = client.post(
        f"/api/conversations/{cid}/messages",
        json={
            "mode": "ingredients",
            "ingredients_text": "tomato",
            "expected_preference_revision": 0,
            "idempotency_key": "turn-ing-1",
        },
    )
    assert ing.status_code == 200
    ing_data = ing.json()
    assert ing_data["reply"]["status"] == "SUCCESS"
    query_id = ing_data["reply"]["query_id"]
    cards = ing_data["results"]["local_cards"] + ing_data["results"]["other_cards"]
    soup_card = next(card for card in cards if card["title"] == "Tomato Soup")

    opened = client.post(
        f"/api/conversations/{cid}/recipes/open",
        json={
            "query_id": query_id,
            "candidate_id": soup_card["candidate_id"],
            "idempotency_key": "open-soup-1",
        },
    )
    assert opened.status_code == 200
    detail_reply = opened.json()["reply"]
    assert detail_reply["status"] == "SUCCESS"
    detail = detail_reply["detail"]
    assert detail["name"] == "Tomato Soup"
    assert detail["comparison"]["mode"] == "have_need"
    have_names = {item["canonical_name"] for item in detail["comparison"]["have"]}
    need_names = {item["canonical_name"] for item in detail["comparison"]["need"]}
    assert "tomato" in have_names
    assert "onion" in need_names

    sub = client.post(
        f"/api/conversations/{cid}/recipes/{detail['handle_id']}/substitute",
        json={"ingredient": "onion", "idempotency_key": "sub-onion-1"},
    )
    assert sub.status_code == 200
    sub_reply = sub.json()["reply"]
    assert sub_reply["status"] == "SUCCESS"
    substitutes = {
        item["substitute"] for item in sub_reply["facts"]["substitutions"]
    }
    assert "shallots" in substitutes

    dish = client.post(
        f"/api/conversations/{cid}/messages",
        json={
            "mode": "dish",
            "recipe_name": "Tomato Soup",
            "expected_preference_revision": 0,
            "idempotency_key": "turn-dish-1",
        },
    )
    assert dish.status_code == 200
    dish_data = dish.json()
    assert dish_data["reply"]["status"] == "SUCCESS"
    assert dish_data["reply"]["path"] == "recipe_name"
    assert any(
        card["title"] == "Tomato Soup"
        for card in dish_data["results"]["local_cards"]
    )


def test_preferences_rerun_and_relaxation_confirm_and_decline(authed_client):
    client = authed_client
    conv = _create_conversation(client, "Strict calories")
    cid = conv["conversation_id"]

    initial = client.post(
        f"/api/conversations/{cid}/messages",
        json={
            "mode": "ingredients",
            "ingredients_text": "tomato, onion",
            "expected_preference_revision": 0,
            "idempotency_key": "strict-1",
        },
    )
    assert initial.status_code == 200
    assert initial.json()["reply"]["status"] == "SUCCESS"

    tightened = client.put(
        f"/api/conversations/{cid}/preferences",
        json={
            "expected_revision": 0,
            "diet": "vegetarian",
            "max_calories_per_serving": 40,
        },
    )
    assert tightened.status_code == 200, tightened.text
    tight_data = tightened.json()
    assert tight_data["preferences"]["revision"] == 1
    assert tight_data["preferences"]["diet"] == "vegetarian"
    assert tight_data["preferences"]["max_calories_per_serving"] == 40
    assert tight_data["reply"]["status"] == "NO_MATCH"
    proposal = tight_data["relaxation_proposal"]
    assert proposal is not None
    assert proposal["status"] == "open"
    option_kinds = {opt["kind"] for opt in proposal["options"]}
    assert option_kinds == {"CLEAR_DIET"}

    confirmed = client.post(
        f"/api/conversations/{cid}/queries/{tight_data['reply']['query_id']}"
        f"/relaxation/{proposal['proposal_id']}/confirm",
        json={"option_kind": "CLEAR_DIET"},
    )
    assert confirmed.status_code == 200, confirmed.text
    confirmed_data = confirmed.json()
    assert confirmed_data["preferences"]["revision"] == 2
    assert confirmed_data["preferences"]["diet"] == "any"
    assert confirmed_data["preferences"]["max_calories_per_serving"] == 40
    assert confirmed_data["relaxation_proposal"] is None
    assert confirmed_data["reply"]["query_id"] is not None

    # Create a second proposal (diet restriction) and decline it.
    tightened_again = client.put(
        f"/api/conversations/{cid}/preferences",
        json={
            "expected_revision": confirmed_data["preferences"]["revision"],
            "diet": "non-vegetarian",
            "max_calories_per_serving": 200,
        },
    )
    assert tightened_again.status_code == 200
    second_proposal = tightened_again.json()["relaxation_proposal"]
    assert second_proposal is not None
    assert {opt["kind"] for opt in second_proposal["options"]} == {
        "CLEAR_DIET"
    }

    declined = client.post(
        f"/api/conversations/{cid}/relaxation/{second_proposal['proposal_id']}/decline"
    )
    assert declined.status_code == 200
    assert declined.json()["relaxation_proposal"]["status"] == "declined"

    cleared = client.put(
        f"/api/conversations/{cid}/preferences",
        json={
            "expected_revision": tightened_again.json()["preferences"]["revision"],
            "clear_fields": ["diet", "max_calories_per_serving"],
        },
    )
    assert cleared.status_code == 200
    cleared_prefs = cleared.json()["preferences"]
    assert cleared_prefs["diet"] == "any"
    assert cleared_prefs["max_calories_per_serving"] is None
    assert cleared.json()["reply"]["status"] == "SUCCESS"


def test_dish_search_diet_relaxation_confirmation(authed_client):
    client = authed_client
    conv = _create_conversation(client, "Dish diet relaxation")
    cid = conv["conversation_id"]

    initial = client.post(
        f"/api/conversations/{cid}/messages",
        json={
            "mode": "dish",
            "recipe_name": "Tomato Soup",
            "expected_preference_revision": 0,
            "idempotency_key": "dish-initial",
        },
    )
    assert initial.status_code == 200
    assert initial.json()["reply"]["status"] == "SUCCESS"

    tightened = client.put(
        f"/api/conversations/{cid}/preferences",
        json={"expected_revision": 0, "diet": "non-vegetarian"},
    )
    assert tightened.status_code == 200
    tight_data = tightened.json()
    assert tight_data["reply"]["status"] == "NO_MATCH"
    proposal = tight_data["relaxation_proposal"]
    assert proposal is not None
    assert {opt["kind"] for opt in proposal["options"]} == {"CLEAR_DIET"}

    confirmed = client.post(
        f"/api/conversations/{cid}/queries/{tight_data['reply']['query_id']}"
        f"/relaxation/{proposal['proposal_id']}/confirm",
        json={"option_kind": "CLEAR_DIET"},
    )
    assert confirmed.status_code == 200, confirmed.text
    data = confirmed.json()
    assert data["preferences"]["revision"] == 2
    assert data["preferences"]["diet"] == "any"
    assert data["reply"]["preference_revision"] == 2
    assert data["reply"]["status"] == "SUCCESS"
    assert any(
        card["title"] == "Tomato Soup" for card in data["results"]["local_cards"]
    )


def test_cross_account_conversation_isolation(web_env):
    first = TestClient(web_env.app)
    second = TestClient(web_env.app)
    register_and_verify(first, "owner@example.test")
    register_and_verify(second, "intruder@example.test")

    conv = _create_conversation(first, "Private meal plan")
    cid = conv["conversation_id"]

    assert second.get(f"/api/conversations/{cid}").status_code == 404
    assert (
        second.post(
            f"/api/conversations/{cid}/messages",
            json={"mode": "free", "text": "Tomato Soup"},
        ).status_code
        == 404
    )
    assert (
        second.get(f"/api/export?conversation_id={cid}").status_code == 404
    )
