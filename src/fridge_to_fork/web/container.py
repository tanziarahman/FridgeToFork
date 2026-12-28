"""Service container wiring for the browser API."""

from __future__ import annotations

from dataclasses import dataclass

from ..accounts.service import AccountService
from ..agent_tools.service import AgentService
from ..config import Settings
from ..conversations.service import ConversationService
from ..demo_seed import SeedCoordinator
from ..preferences.service import PreferenceService
from .identity_store import PersistentFakeIdentityProvider
from .local_model import LocalIntentModel


@dataclass
class WebServices:
    settings: Settings
    database_url: str
    identity: object
    accounts: AccountService
    conversations: ConversationService
    preferences: PreferenceService
    agent: AgentService
    seed: SeedCoordinator

    @property
    def results(self):
        return self.agent.adapters.results

    @property
    def search(self):
        return self.agent.search

    @property
    def dev_inbox_enabled(self) -> bool:
        return self.settings.app_env != "production"


def build_services(
    settings: Settings,
    *,
    identity_provider: object | None = None,
    seed_coordinator: SeedCoordinator | None = None,
) -> WebServices:
    identity = identity_provider or PersistentFakeIdentityProvider(
        settings.database_url
    )
    return WebServices(
        settings=settings,
        database_url=settings.database_url,
        identity=identity,
        accounts=AccountService(settings.database_url, identity),
        conversations=ConversationService(settings.database_url),
        preferences=PreferenceService(settings.database_url),
        agent=AgentService(settings.database_url, model=LocalIntentModel()),
        seed=seed_coordinator
        or SeedCoordinator(settings.database_url),
    )
