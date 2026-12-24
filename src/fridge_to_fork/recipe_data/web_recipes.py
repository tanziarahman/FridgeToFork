"""Feature 8 Slice 7 — SSRF guard, web recipe extraction validation, and permitted cache."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import socket
import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Callable, Sequence
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from ..ingredient_search.contracts import PreferenceValueStatus
from .errors import RecipeDataError, SnapshotStorageError
from .nutrition import NutrientValue, RecipeNutritionProfile
from .schema import ensure_schema

MAX_REDIRECT_HOPS = 3
MAX_TITLE_LENGTH = 160
MAX_INGREDIENT_LINES = 40
MAX_STEPS = 30
MAX_FIELD_LENGTH = 600
MAX_AGGREGATE_CHARS = 12000

_HTML_TAG_RE = re.compile(r"<[^>]*>")
_SCRIPT_STYLE_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL
)
_QUANTITY_RE = re.compile(r"\b\d+(?:[./]\d+)?\b")


class SsrfBlockedError(RecipeDataError):
    """Raised when an external URL fails HTTPS, port, IP, or redirect checks."""


class WebRecipeDisposition(StrEnum):
    CACHED = "CACHED"
    TRANSIENT_ONLY = "TRANSIENT_ONLY"
    REJECTED = "REJECTED"


class SourcePermissionPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    display_permitted: bool = False
    cache_permitted: bool = False
    transient_detail_permitted: bool = True
    permission_basis: str = ""


class RawWebRecipeCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    query_dish_name: str
    title: str
    source_url: str
    ingredients: tuple[str, ...]
    instructions: tuple[str, ...]
    servings: int | None = None
    prep_time_mins: int | None = None
    cook_time_mins: int | None = None
    permission: SourcePermissionPolicy = Field(default_factory=SourcePermissionPolicy)
    parser_version: str = "web-parser-v1"
    pricing_version: str = "web-pricing-v1"


class ValidatedWebRecipe(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    web_recipe_id: str
    title: str
    source_tag: str = "From the web"
    source_url: str
    ingredients: tuple[str, ...]
    steps: tuple[str, ...]
    servings: int | None = None
    prep_time_mins: int | None = None
    cook_time_mins: int | None = None
    nutrition: RecipeNutritionProfile
    permission_basis: str
    transient_detail_permitted: bool = True
    cached: bool = False


class WebValidationOutcome(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    disposition: WebRecipeDisposition
    recipe: ValidatedWebRecipe | None = None
    cache_key: str | None = None
    transient_ref: str | None = None
    rejection_reason: str | None = None


def _default_dns_resolver(hostname: str) -> tuple[str, ...]:
    try:
        infos = socket.getaddrinfo(hostname, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise SsrfBlockedError(f"unable to resolve hostname '{hostname}'") from exc
    ips = tuple(dict.fromkeys(str(info[4][0]) for info in infos))
    if not ips:
        raise SsrfBlockedError(f"no IP addresses resolved for '{hostname}'")
    return ips


def _check_public_ip(ip_text: str) -> None:
    cleaned = ip_text.strip().strip("[]")
    if "%" in cleaned:
        raise SsrfBlockedError("zone-scoped IPv6 addresses are forbidden")
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError as exc:
        raise SsrfBlockedError(f"invalid IP address '{ip_text}'") from exc

    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
        or (
            isinstance(addr, ipaddress.IPv4Address)
            and addr in ipaddress.ip_network("100.64.0.0/10")
        )
    ):
        raise SsrfBlockedError(f"non-public destination IP '{addr}' is blocked")


def _validate_single_https_url(
    url: str,
    dns_resolver: Callable[[str], Sequence[str]],
) -> str:
    text = url.strip()
    if not text or len(text) > 512:
        raise SsrfBlockedError("URL is empty or exceeds maximum length")
    parsed = urlparse(text)
    if parsed.scheme.casefold() != "https":
        raise SsrfBlockedError("only https:// URLs are permitted")
    if parsed.username or parsed.password:
        raise SsrfBlockedError("embedded URL credentials are forbidden")
    try:
        port = parsed.port
    except ValueError as exc:
        raise SsrfBlockedError("invalid URL port") from exc
    if port not in (None, 443):
        raise SsrfBlockedError("only port 443 is permitted")

    host = parsed.hostname
    if not host:
        raise SsrfBlockedError("URL hostname is required")
    lowered_host = host.casefold()
    if lowered_host in {"localhost", "metadata", "metadata.google.internal"} or lowered_host.endswith(
        (".localhost", ".local", ".internal")
    ):
        raise SsrfBlockedError(f"blocked internal hostname '{host}'")

    try:
        ipaddress.ip_address(lowered_host)
    except ValueError:
        resolved_ips = dns_resolver(lowered_host)
        if not resolved_ips:
            raise SsrfBlockedError("DNS returned no addresses")
        for ip_str in resolved_ips:
            _check_public_ip(ip_str)
    else:
        _check_public_ip(lowered_host)

    return text


def validate_external_https_url(
    url: str,
    *,
    redirect_chain: Sequence[str] = (),
    dns_resolver: Callable[[str], Sequence[str]] | None = None,
) -> str:
    resolver = dns_resolver or _default_dns_resolver
    if len(redirect_chain) > MAX_REDIRECT_HOPS:
        raise SsrfBlockedError("redirect hop limit exceeded")

    visited: set[str] = set()
    final_url = _validate_single_https_url(url, resolver)
    visited.add(final_url)

    for hop in redirect_chain:
        checked = _validate_single_https_url(hop, resolver)
        if checked in visited:
            raise SsrfBlockedError("redirect loop detected")
        visited.add(checked)
        final_url = checked
    return final_url


def sanitize_untrusted_text(raw: str, *, max_len: int = MAX_FIELD_LENGTH) -> str:
    no_scripts = _SCRIPT_STYLE_RE.sub(" ", raw)
    no_tags = _HTML_TAG_RE.sub(" ", no_scripts)
    collapsed = " ".join(no_tags.split())
    return collapsed[:max_len]


def _unverified_web_nutrition() -> RecipeNutritionProfile:
    unavail = NutrientValue(
        value=None,
        unit="kcal",
        status=PreferenceValueStatus.UNAVAILABLE,
        provenance="web:unverified",
    )
    unavail_g = NutrientValue(
        value=None,
        unit="g",
        status=PreferenceValueStatus.UNAVAILABLE,
        provenance="web:unverified",
    )
    return RecipeNutritionProfile(
        calories=unavail,
        protein_g=unavail_g,
        carbs_g=unavail_g,
        fat_g=unavail_g,
        hard_match_eligible=False,
        disqualification_reasons=("unverified web nutrition",),
    )


class TransientWebRecipeStore:
    """Short-lived in-memory handle store for display-only web recipes (F6-D11/F7-D07)."""

    def __init__(self, *, default_ttl_seconds: int = 900) -> None:
        self._default_ttl = default_ttl_seconds
        self._entries: dict[str, tuple[datetime, ValidatedWebRecipe]] = {}

    def put(
        self,
        recipe: ValidatedWebRecipe,
        *,
        now: datetime | None = None,
        ttl_seconds: int | None = None,
    ) -> str:
        ts = now or datetime.now(UTC)
        ttl = self._default_ttl if ttl_seconds is None else ttl_seconds
        handle = f"trans-web-{uuid.uuid4().hex[:16]}"
        self._entries[handle] = (ts + timedelta(seconds=max(1, ttl)), recipe)
        return handle

    def get(
        self, handle: str, *, now: datetime | None = None
    ) -> ValidatedWebRecipe | None:
        ts = now or datetime.now(UTC)
        record = self._entries.get(handle)
        if record is None:
            return None
        expires_at, recipe = record
        if ts >= expires_at:
            self._entries.pop(handle, None)
            return None
        return recipe


def normalize_web_query_key(query_dish_name: str) -> str:
    return " ".join(query_dish_name.strip().casefold().split())


def compute_web_cache_key(normalized_query: str, source_url: str) -> str:
    raw = f"{normalized_query}|{source_url.strip()}".encode("utf-8")
    return "webcache-" + hashlib.sha256(raw).hexdigest()[:24]


def process_and_store_web_candidate(
    database_url: str,
    candidate: RawWebRecipeCandidate,
    *,
    transient_store: TransientWebRecipeStore,
    now: datetime | None = None,
    ttl_seconds: int = 86400,
    dns_resolver: Callable[[str], Sequence[str]] | None = None,
) -> WebValidationOutcome:
    if not candidate.permission.display_permitted:
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.REJECTED,
            rejection_reason="source terms do not permit display",
        )

    try:
        checked_url = validate_external_https_url(
            candidate.source_url, dns_resolver=dns_resolver
        )
    except SsrfBlockedError as exc:
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.REJECTED,
            rejection_reason=str(exc),
        )

    title = sanitize_untrusted_text(candidate.title, max_len=MAX_TITLE_LENGTH)
    if not title:
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.REJECTED,
            rejection_reason="missing recipe title",
        )

    if (
        not candidate.ingredients
        or len(candidate.ingredients) > MAX_INGREDIENT_LINES
        or not candidate.instructions
        or len(candidate.instructions) > MAX_STEPS
    ):
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.REJECTED,
            rejection_reason="missing or out-of-bounds ingredients/instructions",
        )

    clean_ingredients = tuple(
        sanitize_untrusted_text(line) for line in candidate.ingredients if line.strip()
    )
    clean_steps = tuple(
        sanitize_untrusted_text(step) for step in candidate.instructions if step.strip()
    )
    if not clean_ingredients or not clean_steps:
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.REJECTED,
            rejection_reason="sanitized ingredients or steps are empty",
        )

    total_chars = (
        len(title)
        + sum(len(x) for x in clean_ingredients)
        + sum(len(x) for x in clean_steps)
    )
    if total_chars > MAX_AGGREGATE_CHARS:
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.REJECTED,
            rejection_reason="aggregate web payload exceeds safety cap",
        )

    # Display quality gate requires ingredient quantities
    with_qty = sum(1 for line in clean_ingredients if _QUANTITY_RE.search(line))
    if with_qty == 0:
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.REJECTED,
            rejection_reason="ingredients lack measurable quantities",
        )

    norm_query = normalize_web_query_key(candidate.query_dish_name)
    cache_key = compute_web_cache_key(norm_query, checked_url)
    nutrition = _unverified_web_nutrition()

    # Stricter cache quality gate: cache_permitted + permission_basis + >=2 ingredients with quantities + >=2 steps
    can_cache = (
        candidate.permission.cache_permitted
        and bool(candidate.permission.permission_basis.strip())
        and len(clean_ingredients) >= 2
        and with_qty == len(clean_ingredients)
        and len(clean_steps) >= 2
    )

    ts = now or datetime.now(UTC)
    validated = ValidatedWebRecipe(
        web_recipe_id=cache_key if can_cache else f"transient-{uuid.uuid4().hex[:12]}",
        title=title,
        source_url=checked_url,
        ingredients=clean_ingredients,
        steps=clean_steps,
        servings=candidate.servings if (candidate.servings or 0) > 0 else None,
        prep_time_mins=(
            candidate.prep_time_mins if (candidate.prep_time_mins or 0) > 0 else None
        ),
        cook_time_mins=(
            candidate.cook_time_mins if (candidate.cook_time_mins or 0) > 0 else None
        ),
        nutrition=nutrition,
        permission_basis=candidate.permission.permission_basis.strip() or "display-only",
        transient_detail_permitted=candidate.permission.transient_detail_permitted,
        cached=can_cache,
    )

    if not can_cache:
        t_ref = (
            transient_store.put(validated, now=ts)
            if candidate.permission.transient_detail_permitted
            else None
        )
        return WebValidationOutcome(
            disposition=WebRecipeDisposition.TRANSIENT_ONLY,
            recipe=validated,
            transient_ref=t_ref,
        )

    expires_at = ts + timedelta(seconds=max(60, ttl_seconds))
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO permitted_web_recipe_cache (
                        cache_key, normalized_query, title, source_url,
                        ingredients, steps, servings, prep_time_mins, cook_time_mins,
                        permission_basis, parser_version, pricing_version,
                        nutrition, fetched_at, expires_at
                    ) VALUES (
                        %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s,
                        %s, %s, %s, %s::jsonb, %s, %s
                    )
                    ON CONFLICT (cache_key) DO UPDATE SET
                        title = EXCLUDED.title,
                        ingredients = EXCLUDED.ingredients,
                        steps = EXCLUDED.steps,
                        servings = EXCLUDED.servings,
                        prep_time_mins = EXCLUDED.prep_time_mins,
                        cook_time_mins = EXCLUDED.cook_time_mins,
                        permission_basis = EXCLUDED.permission_basis,
                        parser_version = EXCLUDED.parser_version,
                        pricing_version = EXCLUDED.pricing_version,
                        nutrition = EXCLUDED.nutrition,
                        fetched_at = EXCLUDED.fetched_at,
                        expires_at = EXCLUDED.expires_at
                    """,
                    (
                        cache_key,
                        norm_query,
                        validated.title,
                        validated.source_url,
                        json.dumps(list(validated.ingredients)),
                        json.dumps(list(validated.steps)),
                        validated.servings,
                        validated.prep_time_mins,
                        validated.cook_time_mins,
                        validated.permission_basis,
                        candidate.parser_version,
                        candidate.pricing_version,
                        validated.nutrition.model_dump_json(),
                        ts,
                        expires_at,
                    ),
                )
            connection.commit()
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to persist permitted web recipe") from exc

    return WebValidationOutcome(
        disposition=WebRecipeDisposition.CACHED,
        recipe=validated,
        cache_key=cache_key,
    )


def _web_recipe_from_row(row: dict[str, object]) -> ValidatedWebRecipe:
    return ValidatedWebRecipe(
        web_recipe_id=str(row["cache_key"]),
        title=str(row["title"]),
        source_url=str(row["source_url"]),
        ingredients=tuple(row["ingredients"]),  # type: ignore[arg-type]
        steps=tuple(row["steps"]),  # type: ignore[arg-type]
        servings=row["servings"],  # type: ignore[arg-type]
        prep_time_mins=row["prep_time_mins"],  # type: ignore[arg-type]
        cook_time_mins=row["cook_time_mins"],  # type: ignore[arg-type]
        nutrition=RecipeNutritionProfile.model_validate(row["nutrition"]),
        permission_basis=str(row["permission_basis"]),
        transient_detail_permitted=True,
        cached=True,
    )


def lookup_permitted_web_cache(
    database_url: str,
    query_dish_name: str,
    *,
    now: datetime | None = None,
) -> ValidatedWebRecipe | None:
    ts = now or datetime.now(UTC)
    norm_query = normalize_web_query_key(query_dish_name)
    if not norm_query:
        return None
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT * FROM permitted_web_recipe_cache
                    WHERE normalized_query = %s AND expires_at > %s
                    ORDER BY fetched_at DESC
                    LIMIT 1
                    """,
                    (norm_query, ts),
                )
                row = cursor.fetchone()
        return _web_recipe_from_row(row) if row is not None else None
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to query permitted web recipe cache") from exc


def get_cached_web_recipe_by_key(
    database_url: str,
    cache_key: str,
    *,
    now: datetime | None = None,
) -> ValidatedWebRecipe | None:
    ts = now or datetime.now(UTC)
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT * FROM permitted_web_recipe_cache
                    WHERE cache_key = %s AND expires_at > %s
                    """,
                    (cache_key, ts),
                )
                row = cursor.fetchone()
        return _web_recipe_from_row(row) if row is not None else None
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to read cached web recipe") from exc
