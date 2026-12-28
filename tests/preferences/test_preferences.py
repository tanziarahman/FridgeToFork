"""Error-first tests for Feature 3 preference validation and conversation state."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from pydantic import ValidationError

from fridge_to_fork.accounts import AccountService, FakeIdentityProvider
from fridge_to_fork.conversations import ConversationNotFoundError, ConversationService
from fridge_to_fork.ingredient_search.contracts import DietPreference, NutritionGoal
from fridge_to_fork.preferences import (
    PreferenceField,
    PreferenceRevisionConflict,
    PreferenceService,
    PreferenceState,
    PreferenceUpdate,
    PreferenceValidationError,
    merge_preferences,
)


@pytest.fixture
def context(isolated_database_url):
    provider = FakeIdentityProvider()
    accounts = AccountService(isolated_database_url, provider)
    accounts.register("pref@example.test", "secret-pass-1")
    session = accounts.verify_registration(
        "pref@example.test", provider.last_otp_for("pref@example.test")
    )
    conversations = ConversationService(isolated_database_url)
    conversation = conversations.create(session.account_id)
    preferences = PreferenceService(isolated_database_url)
    return session.account_id, conversation, preferences


def test_invalid_preference_values_are_rejected_by_contract():
    with pytest.raises(ValidationError):
        PreferenceUpdate(diet="keto")
    with pytest.raises(ValidationError):
        PreferenceUpdate(max_calories_per_serving=0)
    with pytest.raises(ValidationError):
        PreferenceUpdate(max_calories_per_serving=5001)
    with pytest.raises(ValidationError):
        PreferenceUpdate(max_calories_per_serving=200.5)
    with pytest.raises(ValidationError):
        PreferenceUpdate(max_calories_per_serving=float("inf"))
    with pytest.raises(ValidationError):
        PreferenceUpdate(max_calories_per_serving=True)
    with pytest.raises(ValidationError):
        PreferenceUpdate(nutrition_goal="high-fiber")
    with pytest.raises(ValidationError):
        PreferenceUpdate(diet="vegetarian", clear_fields=("diet",))


def test_update_partial_clear_defaults_and_revision_conflict(context):
    account_id, conversation, service = context
    cid = conversation.conversation_id
    initial = service.get(account_id, cid)
    assert initial == PreferenceState(conversation_id=cid)

    saved = service.update(account_id, cid, 0, PreferenceUpdate(diet="vegetarian"))
    assert saved.revision == 1
    assert saved.diet is DietPreference.VEGETARIAN
    assert saved.max_calories_per_serving is None

    saved = service.update(
        account_id, cid, 1,
        PreferenceUpdate(max_calories_per_serving=350),
    )
    assert saved.revision == 2
    assert saved.diet is DietPreference.VEGETARIAN
    assert saved.max_calories_per_serving == 350

    saved = service.update(
        account_id, cid, 2,
        PreferenceUpdate(nutrition_goal="high-protein"),
    )
    assert saved.diet is DietPreference.VEGETARIAN
    assert saved.max_calories_per_serving == 350
    assert saved.nutrition_goal is NutritionGoal.HIGH_PROTEIN

    with pytest.raises(PreferenceRevisionConflict):
        service.update(account_id, cid, 1, PreferenceUpdate(diet="any"))
    current = service.get(account_id, cid)
    assert current.diet is DietPreference.VEGETARIAN
    assert current.revision == 3

    cleared = service.update(
        account_id, cid, 3, PreferenceUpdate(clear_fields=(PreferenceField.DIET,))
    )
    assert cleared.diet is DietPreference.ANY
    assert cleared.max_calories_per_serving == 350
    assert cleared.nutrition_goal is NutritionGoal.HIGH_PROTEIN
    assert cleared.revision == 4


def test_concurrent_first_preference_updates_serialize_and_reject_loser(
    context, monkeypatch
):
    account_id, conversation, service = context
    cid = conversation.conversation_id
    barrier = Barrier(2)
    # Schema bootstrap is idempotent DDL and would itself contend/deadlock under
    # two simultaneous first writes; the fixture already created the schema.
    monkeypatch.setattr(
        "fridge_to_fork.preferences.service.ensure_app_schema",
        lambda _conn: None,
    )

    def attempt(diet: str):
        barrier.wait(timeout=10)
        try:
            saved = service.update(
                account_id,
                cid,
                0,
                PreferenceUpdate(diet=diet),
            )
            return ("saved", saved)
        except PreferenceRevisionConflict as exc:
            return ("conflict", exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt, ("vegetarian", "non-vegetarian")))

    assert [kind for kind, _ in outcomes].count("saved") == 1
    assert [kind for kind, _ in outcomes].count("conflict") == 1
    winner = next(value for kind, value in outcomes if kind == "saved")
    current = service.get(account_id, cid)
    assert current.revision == 1
    assert current.diet is winner.diet


def test_skip_preserves_and_new_conversation_has_defaults(context):
    account_id, conversation, service = context
    cid = conversation.conversation_id
    service.update(account_id, cid, 0, PreferenceUpdate(diet="non-vegetarian"))
    assert service.get(account_id, cid).diet is DietPreference.NON_VEGETARIAN
    assert service.get(account_id, cid).revision == 1

    other = ConversationService(service._database_url).create(account_id)
    fresh = service.get(account_id, other.conversation_id)
    assert fresh.revision == 0
    assert fresh.diet is DietPreference.ANY


def test_foreign_conversation_cannot_read_or_mutate_preferences(context):
    account_id, conversation, service = context
    with pytest.raises(ConversationNotFoundError):
        service.get("foreign-account", conversation.conversation_id)
    with pytest.raises(ConversationNotFoundError):
        service.update(
            "foreign-account",
            conversation.conversation_id,
            0,
            PreferenceUpdate(diet="vegetarian"),
        )


def test_merge_rejects_explicit_none_for_required_fields():
    current = PreferenceState(conversation_id="c")
    with pytest.raises(PreferenceValidationError):
        merge_preferences(current, PreferenceUpdate(diet=None))
