"""Tests for PersistentFakeIdentityProvider, LocalIntentModel, and demo catalogue seeding."""

from __future__ import annotations

import pytest

from fridge_to_fork.accounts import IdentityAuthenticationError
from fridge_to_fork.demo_seed import (
    SeedCoordinator,
    catalogue_status,
    ensure_demo_catalogue,
)
from fridge_to_fork.web.identity_store import PersistentFakeIdentityProvider
from fridge_to_fork.web.local_model import LocalIntentModel


def test_persistent_fake_identity_survives_new_provider_instances(
    isolated_database_url,
):
    first = PersistentFakeIdentityProvider(isolated_database_url)
    first.register("Persist@Example.Test", "secret-pass-1")
    code = first.last_otp_for("persist@example.test")
    assert code is not None and len(code) == 6

    second = PersistentFakeIdentityProvider(isolated_database_url)
    assert second.last_otp_for("persist@example.test") == code
    session = second.verify_otp("persist@example.test", code)

    third = PersistentFakeIdentityProvider(isolated_database_url)
    verified = third.validate_session(session.session_token)
    assert verified.email == "persist@example.test"

    signed_in = third.sign_in("persist@example.test", "secret-pass-1")
    third.change_password(
        signed_in.session_token, "secret-pass-1", "updated-pass-2"
    )

    fourth = PersistentFakeIdentityProvider(isolated_database_url)
    with pytest.raises(IdentityAuthenticationError):
        fourth.sign_in("persist@example.test", "secret-pass-1")
    relogged = fourth.sign_in("persist@example.test", "updated-pass-2")
    fourth.revoke_session(relogged.session_token)

    fifth = PersistentFakeIdentityProvider(isolated_database_url)
    with pytest.raises(IdentityAuthenticationError):
        fifth.validate_session(relogged.session_token)


def test_local_intent_model_parses_ingredients_dishes_and_clarifications():
    model = LocalIntentModel()
    assert model.interpret_intent(
        context=(), user_text="I have paneer, tomato and onion"
    ) == {
        "path": "ingredients",
        "ingredients_text": "paneer, tomato, onion",
    }
    assert model.interpret_intent(
        context=(), user_text="What can I make with chickpeas and spinach?"
    ) == {
        "path": "ingredients",
        "ingredients_text": "chickpeas, spinach",
    }
    assert model.interpret_intent(
        context=(), user_text="How to make Masala dosa recipe?"
    ) == {
        "path": "recipe_name",
        "recipe_name": "Masala dosa",
    }
    blank = model.interpret_intent(context=(), user_text="   ")
    assert blank["clarification"] is True


def test_demo_seed_normalises_bundle_and_becomes_idempotent(
    isolated_database_url, bundle_builder
):
    before = catalogue_status(isolated_database_url)
    assert before["available"] is False
    assert before["roles_ready"] is False

    written = bundle_builder.write(snapshot_version="unused-by-demo-seed")
    # Deliberately corrupt the pre-existing derived calories/cache files to
    # verify ensure_demo_catalogue builds its own normalized temp bundle.
    written.paths.recipes_with_calories.write_text("corrupt", encoding="utf-8")
    written.paths.kcal_cache.write_text("{}", encoding="utf-8")

    recipe_data_dir = written.root / "recipe-data"
    coordinator = SeedCoordinator(
        isolated_database_url, recipe_data_dir=recipe_data_dir
    )
    first = coordinator.seed_now()
    assert first["state"] == "ready"
    assert first["seeded"] is True
    assert first["recipe_count"] == 3
    assert first["classified_recipes"] >= 2

    after = catalogue_status(isolated_database_url)
    assert after["available"] is True
    assert after["roles_ready"] is True
    assert after["recipe_count"] == 3

    second = ensure_demo_catalogue(
        isolated_database_url, recipe_data_dir=recipe_data_dir
    )
    assert second["seeded"] is False
    assert second["recipe_count"] == 3
