"""Shared fixtures for Feature 10 agent-tools tests."""

from __future__ import annotations

from argparse import Namespace

import pytest

from fridge_to_fork.accounts import AccountService, FakeIdentityProvider
from fridge_to_fork.conversations import ConversationService
from fridge_to_fork.ingredient_roles.classifier import FakeRoleClassifier
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.roles import (
    ClassificationRunRequest,
    run_role_classification,
)
from fridge_to_fork.recipe_data.snapshots.promotion import promote_snapshot

SNAPSHOT_VERSION = "snap-agent"


def seed_catalogue(bundle_builder, database_url: str) -> None:
    written = bundle_builder.write(
        snapshot_version=SNAPSHOT_VERSION,
        source_rows=bundle_builder.default_source_rows(),
        nutrition_rows=bundle_builder.default_nutrition_rows(),
        gram_rows=bundle_builder.default_gram_rows(),
    )
    staged = stage_import(database_url, written.request)
    assert staged.status.value == "validated"
    run_role_classification(
        database_url,
        ClassificationRunRequest(
            snapshot_version=SNAPSHOT_VERSION,
            classifier_version="cls-agent-v1",
            report_root=written.request.report_root,
        ),
        FakeRoleClassifier(),
    )
    promote_snapshot(database_url, SNAPSHOT_VERSION, approved_by="owner@demo")


@pytest.fixture
def seeded_agent_env(isolated_database_url, bundle_builder):
    database_url = isolated_database_url
    seed_catalogue(bundle_builder, database_url)
    provider = FakeIdentityProvider()
    accounts = AccountService(database_url, provider)
    accounts.register("agent@example.test", "secret-pass-1")
    session = accounts.verify_registration(
        "agent@example.test", provider.last_otp_for("agent@example.test")
    )
    conversation = ConversationService(database_url).create(session.account_id)
    classifier = FakeRoleClassifier()
    return Namespace(
        database_url=database_url,
        owner=session.account_id,
        cid=conversation.conversation_id,
        snapshot=SNAPSHOT_VERSION,
        classifier=classifier,
    )


@pytest.fixture
def empty_agent_env(isolated_database_url):
    """Account + conversation without any catalogue snapshot."""
    database_url = isolated_database_url
    provider = FakeIdentityProvider()
    accounts = AccountService(database_url, provider)
    accounts.register("empty@example.test", "secret-pass-1")
    session = accounts.verify_registration(
        "empty@example.test", provider.last_otp_for("empty@example.test")
    )
    conversation = ConversationService(database_url).create(session.account_id)
    return Namespace(
        database_url=database_url,
        owner=session.account_id,
        cid=conversation.conversation_id,
    )
