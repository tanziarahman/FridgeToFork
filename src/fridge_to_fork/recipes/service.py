"""Feature 7 selection handles, recipe details, comparison, substitutions, related content."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Callable, Protocol, Sequence

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from ..app_schema import ensure_app_schema
from ..ingredient_search.contracts import IngredientRole, RoleReviewStatus
from ..recipe_data.detail_read import (
    DetailIngredientLine,
    LocalRecipeDetailRecord,
    get_local_recipe_detail,
)
from ..recipe_data.errors import RecipeDataError
from ..recipe_data.nutrition import RecipeNutritionProfile
from ..recipe_data.schema import ensure_schema
from ..recipe_data.substitutions import SubstitutionSuggestion, suggest_ingredient_substitute
from ..recipe_data.web_recipes import (
    TransientWebRecipeStore,
    ValidatedWebRecipe,
    get_cached_web_recipe_by_key,
    validate_external_https_url,
)
from ..search_results.service import ResultsService
from ..search_start.contracts import SearchExecutionResult


class SelectionError(RuntimeError):
    """Base selection/detail error safe to show to the user."""


class SelectionNotFoundError(SelectionError):
    pass


class SelectionExpiredError(SelectionError):
    pass


class DetailUnavailableError(SelectionError):
    pass


class DetailValidationError(SelectionError):
    pass


class DetailStorageError(SelectionError):
    pass


class SelectionHandle(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    handle_id: str
    account_id: str
    conversation_id: str
    source: str
    generation: int
    expires_at: datetime


class RecipeIngredientView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical_name: str
    raw_text: str
    quantity: float | None = None
    unit: str | None = None
    role: IngredientRole | None = None
    role_review_status: RoleReviewStatus = RoleReviewStatus.PENDING_REVIEW
    optional: bool = False
    status: str = "UNKNOWN"
    substitutable: bool = False


class IngredientComparison(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: str
    have: tuple[RecipeIngredientView, ...] = ()
    need: tuple[RecipeIngredientView, ...] = ()
    optional_missing: tuple[RecipeIngredientView, ...] = ()
    uncertain: tuple[RecipeIngredientView, ...] = ()
    all_ingredients: tuple[RecipeIngredientView, ...] = ()


class RelatedLink(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    url: str
    kind: str


class RelatedContent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    articles: tuple[RelatedLink, ...] = ()
    videos: tuple[RelatedLink, ...] = ()

    @property
    def present(self) -> bool:
        return bool(self.articles or self.videos)


class RecipeDetailView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    handle_id: str
    source: str
    source_tag: str
    recipe_id: str
    name: str
    snapshot_version: str | None = None
    cuisine: str | None = None
    course: str | None = None
    diet_label: str | None = None
    prep_time_mins: int | None = None
    cook_time_mins: int | None = None
    total_time_mins: int | None = None
    servings: int | None = None
    image_reference: str | None = None
    source_url: str | None = None
    steps: tuple[str, ...] = ()
    nutrition: RecipeNutritionProfile
    comparison: IngredientComparison
    related_content: RelatedContent = RelatedContent()
    unverified_web: bool = False


class RelatedContentTools(Protocol):
    def find_articles(self, recipe_name: str) -> Sequence[Any]: ...

    def find_videos(self, recipe_name: str) -> Sequence[Any]: ...


class SelectionHandleService:
    def __init__(
        self,
        database_url: str,
        *,
        clock: Callable[[], datetime] | None = None,
        ttl_seconds: int = 1800,
    ) -> None:
        self._database_url = database_url
        self._clock = clock or (lambda: datetime.now(UTC))
        self._ttl = max(60, ttl_seconds)
        self._results = ResultsService(database_url, clock=self._clock)

    def create_handle(
        self,
        account_id: str,
        conversation_id: str,
        *,
        query_id: str,
        candidate_id: str,
    ) -> SelectionHandle:
        result = self._load_result(account_id, query_id)
        if result.conversation_id != conversation_id:
            raise SelectionNotFoundError("Search result not found.")
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT account_id, active_generation
                        FROM app_conversation
                        WHERE conversation_id = %s AND account_id = %s
                          AND deleted_at IS NULL
                        """,
                        (conversation_id, account_id),
                    )
                    conversation = cursor.fetchone()
        except psycopg.Error as exc:
            raise DetailStorageError("Unable to verify selection ownership.") from exc
        if conversation is None:
            raise SelectionNotFoundError("Conversation not found.")
        if int(conversation["active_generation"]) != result.generation:
            raise SelectionExpiredError(
                "These results are stale; rerun the search before selecting."
            )
        reliable, other = self._results.build_cards(result)
        candidate = next(
            (card for card in (*reliable, *other) if card.candidate_id == candidate_id),
            None,
        )
        if candidate is None:
            raise SelectionNotFoundError("Selected result is not part of this search.")
        if candidate.source.value == "web":
            ref: dict[str, Any] = {
                "source": "web",
                "cache_key": candidate.web_cache_key,
                "transient_ref": candidate.web_transient_ref,
                "source_url": candidate.source_url,
                "search_path": result.path.value,
            }
        else:
            srno = candidate.candidate_id.rsplit(":", 1)[-1]
            ref = {
                "source": "local",
                "snapshot_version": candidate.snapshot_version,
                "source_srno": srno,
                "search_path": result.path.value,
                "recognized_user_ingredients": list(
                    result.recognized_ingredient_names
                ),
            }
        handle_id = f"sel-{uuid.uuid4().hex[:20]}"
        expires_at = now + timedelta(seconds=self._ttl)
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO app_selection_handle (
                            handle_id, account_id, conversation_id, source,
                            recipe_ref, generation, created_at, expires_at
                        ) VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s)
                        """,
                        (
                            handle_id,
                            account_id,
                            conversation_id,
                            candidate.source.value,
                            json.dumps(ref),
                            result.generation,
                            now,
                            expires_at,
                        ),
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise DetailStorageError("Unable to bind the selected result.") from exc
        return SelectionHandle(
            handle_id=handle_id,
            account_id=account_id,
            conversation_id=conversation_id,
            source=candidate.source.value,
            generation=result.generation,
            expires_at=expires_at,
        )

    def _load_result(self, account_id: str, query_id: str) -> SearchExecutionResult:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        "SELECT payload FROM app_search_result_state WHERE query_id = %s AND account_id = %s",
                        (query_id, account_id),
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise DetailStorageError("Unable to read search results.") from exc
        if row is None:
            raise SelectionNotFoundError("Search result not found.")
        return SearchExecutionResult.model_validate(row["payload"])

    def resolve(
        self,
        account_id: str,
        conversation_id: str,
        handle_id: str,
    ) -> tuple[str, dict[str, Any], dict[str, Any]]:
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT h.handle_id, h.account_id, h.conversation_id,
                               h.source, h.recipe_ref, h.generation, h.expires_at,
                               c.active_generation
                        FROM app_selection_handle h
                        JOIN app_conversation c
                          ON c.conversation_id = h.conversation_id
                         AND c.account_id = h.account_id
                        WHERE h.handle_id = %s AND h.account_id = %s
                          AND h.conversation_id = %s AND c.deleted_at IS NULL
                        """,
                        (handle_id, account_id, conversation_id),
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise DetailStorageError("Unable to resolve selection.") from exc
        if row is None:
            raise SelectionNotFoundError("Selection not found.")
        if row["expires_at"] <= now:
            raise SelectionExpiredError("Selection has expired; return to results.")
        if int(row["generation"]) != int(row["active_generation"]):
            raise SelectionExpiredError(
                "Selection belongs to stale results; return to results."
            )
        if int(row["generation"]) == 0:
            raise SelectionExpiredError("Selection is not valid.")
        ref = row["recipe_ref"] or {}
        if not isinstance(ref, dict):
            raise SelectionNotFoundError("Selection is not found.")
        return str(row["source"]), ref, dict(row)


class RecipeDetailService:
    def __init__(
        self,
        database_url: str,
        *,
        handle_service: SelectionHandleService | None = None,
        transient_store: TransientWebRecipeStore | None = None,
        related_tools: RelatedContentTools | None = None,
        dns_resolver: Callable[[str], Sequence[str]] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._database_url = database_url
        self._clock = clock or (lambda: datetime.now(UTC))
        self._handles = handle_service or SelectionHandleService(
            database_url, clock=self._clock
        )
        self._transient_store = transient_store
        self._related_tools = related_tools
        self._dns_resolver = dns_resolver

    def open_detail(
        self, account_id: str, conversation_id: str, handle_id: str
    ) -> RecipeDetailView:
        source, ref, handle_row = self._handles.resolve(
            account_id, conversation_id, handle_id
        )
        ref_source = str(ref.get("source") or "")
        if ref_source != source:
            raise DetailUnavailableError(
                "Selection source does not match the stored recipe reference."
            )
        if source == "local":
            view = self._open_local(handle_row, ref)
        elif source == "web":
            view = self._open_web(handle_row, ref)
        else:
            raise DetailUnavailableError("Unsupported recipe source.")
        if self._related_tools is not None:
            related = collect_related_content(
                view.name,
                self._related_tools,
                dns_resolver=self._dns_resolver,
            )
            view = view.model_copy(update={"related_content": related})
        return view

    def _active_snapshot(self) -> str | None:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise DetailStorageError("Unable to verify catalogue snapshot.") from exc
        return str(row["snapshot_version"]) if row is not None else None

    def _open_local(
        self, handle_row: dict[str, Any], ref: dict[str, Any]
    ) -> RecipeDetailView:
        snapshot_version = str(ref.get("snapshot_version") or "")
        source_srno = str(ref.get("source_srno") or "")
        if not snapshot_version or not source_srno:
            raise DetailUnavailableError("Local recipe reference is incomplete.")
        active_snapshot = self._active_snapshot()
        if active_snapshot != snapshot_version:
            raise DetailUnavailableError(
                "This result belongs to an older catalogue snapshot; return to results."
            )
        try:
            record = get_local_recipe_detail(
                self._database_url,
                snapshot_version=snapshot_version,
                source_srno=source_srno,
            )
        except RecipeDataError as exc:
            raise DetailStorageError("Unable to load recipe details.") from exc
        if record is None:
            raise DetailUnavailableError("Recipe is no longer available.")
        search_path = str(ref.get("search_path") or "")
        recognized = tuple(
            str(name) for name in ref.get("recognized_user_ingredients") or ()
        )
        comparison = build_local_comparison(record, recognized, search_path)
        return RecipeDetailView(
            handle_id=str(handle_row["handle_id"]),
            source="local",
            source_tag="Local",
            recipe_id=record.recipe_id,
            name=record.name,
            snapshot_version=record.snapshot_version,
            cuisine=record.cuisine,
            course=record.course,
            diet_label=record.diet_label,
            prep_time_mins=record.prep_time_mins,
            cook_time_mins=record.cook_time_mins,
            total_time_mins=record.total_time_mins,
            servings=record.servings,
            image_reference=record.image_reference,
            source_url=record.source_url,
            steps=record.steps,
            nutrition=record.nutrition,
            comparison=comparison,
            unverified_web=False,
        )

    def _open_web(
        self, handle_row: dict[str, Any], ref: dict[str, Any]
    ) -> RecipeDetailView:
        now = self._clock()
        cache_key = ref.get("cache_key")
        transient_ref = ref.get("transient_ref")
        recipe: ValidatedWebRecipe | None = None
        if cache_key:
            try:
                recipe = get_cached_web_recipe_by_key(
                    self._database_url, str(cache_key), now=now
                )
            except RecipeDataError as exc:
                raise DetailStorageError("Unable to read web recipe cache.") from exc
            if recipe is None:
                raise DetailUnavailableError(
                    "This web recipe is no longer available; return to results."
                )
        elif transient_ref:
            if self._transient_store is None:
                raise DetailUnavailableError(
                    "Web recipe reference is no longer available."
                )
            recipe = self._transient_store.get(str(transient_ref), now=now)
            if recipe is None:
                raise DetailUnavailableError(
                    "This web recipe reference has expired; return to results."
                )
        else:
            raise DetailUnavailableError("Web recipe reference is missing.")
        if not recipe.source_url.startswith("https://"):
            raise DetailUnavailableError("Web recipe source is not permitted.")
        if recipe.permission_basis.strip() == "":
            raise DetailUnavailableError("Web recipe source is not permitted.")
        lines = tuple(
            RecipeIngredientView(
                canonical_name=ingredient.casefold(),
                raw_text=ingredient,
                optional=False,
                status="PLAIN",
                substitutable=False,
            )
            for ingredient in recipe.ingredients
        )
        comparison = IngredientComparison(mode="plain", all_ingredients=lines)
        return RecipeDetailView(
            handle_id=str(handle_row["handle_id"]),
            source="web",
            source_tag="From the web",
            recipe_id=recipe.web_recipe_id,
            name=recipe.title,
            snapshot_version=None,
            prep_time_mins=recipe.prep_time_mins,
            cook_time_mins=recipe.cook_time_mins,
            total_time_mins=(
                (recipe.prep_time_mins or 0) + (recipe.cook_time_mins or 0)
            )
            if (recipe.prep_time_mins or recipe.cook_time_mins)
            else None,
            servings=recipe.servings,
            image_reference=None,
            source_url=recipe.source_url,
            steps=recipe.steps,
            nutrition=recipe.nutrition,
            comparison=comparison,
            unverified_web=True,
        )

    def suggest_substitute(
        self,
        account_id: str,
        conversation_id: str,
        handle_id: str,
        ingredient: str,
    ) -> tuple[SubstitutionSuggestion, ...]:
        detail = self.open_detail(account_id, conversation_id, handle_id)
        if detail.source != "local" or detail.comparison.mode != "have_need":
            raise DetailValidationError(
                "Substitutions are only available for ingredient-search details."
            )
        canonical = " ".join(ingredient.strip().casefold().split())
        if not canonical:
            raise DetailValidationError("Ingredient is required.")
        needed = {
            item.canonical_name.casefold(): item for item in detail.comparison.need
        }
        if canonical not in needed:
            raise DetailValidationError(
                "Substitutions are only offered for missing essential ingredients."
            )
        try:
            return suggest_ingredient_substitute(needed[canonical].canonical_name)
        except Exception:
            return ()


def build_local_comparison(
    record: LocalRecipeDetailRecord,
    recognized_user_ingredients: Sequence[str],
    search_path: str,
) -> IngredientComparison:
    user_keys = {
        " ".join(str(name).strip().casefold().split())
        for name in recognized_user_ingredients
        if str(name).strip()
    }
    all_lines: list[RecipeIngredientView] = []
    grouped: dict[str, list[DetailIngredientLine]] = {}
    for line in record.ingredients:
        grouped.setdefault(line.canonical_name.strip().casefold(), []).append(line)

    have: list[RecipeIngredientView] = []
    need: list[RecipeIngredientView] = []
    optional_missing: list[RecipeIngredientView] = []
    uncertain: list[RecipeIngredientView] = []

    for key, lines in grouped.items():
        first = lines[0]
        approved_roles = {
            line.role
            for line in lines
            if line.role is not None
            and line.role_review_status is RoleReviewStatus.APPROVED
        }
        role: IngredientRole | None = None
        if IngredientRole.ESSENTIAL in approved_roles:
            role = IngredientRole.ESSENTIAL
        elif IngredientRole.OPTIONAL in approved_roles:
            role = IngredientRole.OPTIONAL
        review_status = (
            RoleReviewStatus.APPROVED
            if role is not None
            else first.role_review_status
        )
        if search_path == "ingredients":
            if key in user_keys:
                status = "HAVE"
                optional = role is IngredientRole.OPTIONAL
            elif role is IngredientRole.ESSENTIAL:
                status = "NEED"
                optional = False
            elif role is IngredientRole.OPTIONAL:
                status = "OPTIONAL"
                optional = True
            else:
                status = "UNKNOWN_ROLE"
                optional = False
        else:
            status = "PLAIN"
            optional = role is IngredientRole.OPTIONAL
        view = RecipeIngredientView(
            canonical_name=first.canonical_name,
            raw_text=", ".join(line.raw_text for line in lines),
            quantity=sum(line.quantity for line in lines if line.quantity is not None)
            if any(line.quantity is not None for line in lines)
            else None,
            unit=first.unit,
            role=role,
            role_review_status=review_status,
            optional=optional,
            status=status,
            substitutable=status == "NEED",
        )
        all_lines.append(view)
        if search_path != "ingredients":
            continue
        if status == "HAVE":
            have.append(view)
        elif status == "NEED":
            need.append(view)
        elif status == "OPTIONAL":
            optional_missing.append(view)
        else:
            uncertain.append(view)
    return IngredientComparison(
        mode="have_need" if search_path == "ingredients" else "plain",
        have=tuple(have),
        need=tuple(need),
        optional_missing=tuple(optional_missing),
        uncertain=tuple(uncertain),
        all_ingredients=tuple(all_lines),
    )


def collect_related_content(
    recipe_name: str,
    tools: RelatedContentTools,
    *,
    dns_resolver: Callable[[str], Sequence[str]] | None = None,
    max_per_type: int = 2,
) -> RelatedContent:
    def fetch(kind: str, method_name: str) -> tuple[RelatedLink, ...]:
        method = getattr(tools, method_name, None)
        if not callable(method):
            return ()
        try:
            raw_items = method(recipe_name)
        except Exception:
            return ()
        links: list[RelatedLink] = []
        seen: set[str] = set()
        for item in raw_items or ():
            if isinstance(item, dict):
                title = item.get("title")
                url = item.get("url")
            else:
                title = getattr(item, "title", None)
                url = getattr(item, "url", None)
            if not isinstance(title, str) or not isinstance(url, str):
                continue
            if not title.strip() or not url.strip():
                continue
            try:
                checked = validate_external_https_url(
                    url, dns_resolver=dns_resolver
                )
            except RecipeDataError:
                continue
            if checked in seen:
                continue
            seen.add(checked)
            links.append(
                RelatedLink(
                    title=" ".join(title.split())[:200],
                    url=checked,
                    kind=kind,
                )
            )
            if len(links) >= max_per_type:
                break
        return tuple(links)

    articles = fetch("article", "find_articles")
    videos = fetch("video", "find_videos")
    return RelatedContent(articles=articles, videos=videos)


__all__ = [
    "DetailStorageError",
    "DetailUnavailableError",
    "DetailValidationError",
    "IngredientComparison",
    "RecipeDetailService",
    "RecipeDetailView",
    "RecipeIngredientView",
    "RelatedContent",
    "RelatedContentTools",
    "RelatedLink",
    "SelectionError",
    "SelectionExpiredError",
    "SelectionHandle",
    "SelectionHandleService",
    "SelectionNotFoundError",
    "build_local_comparison",
    "collect_related_content",
]
