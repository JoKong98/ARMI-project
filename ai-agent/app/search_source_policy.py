from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse


DEFAULT_EXCLUDE_DOMAINS = (
    "namu.wiki",
    "blog.naver.com",
    "m.blog.naver.com",
    "blog.daum.net",
    "tistory.com",
    "brunch.co.kr",
    "instagram.com",
    "youtube.com",
    "youtu.be",
    "facebook.com",
    "x.com",
    "twitter.com",
    "threads.net",
    "dcinside.com",
    "fmkorea.com",
)

DETERMINISTIC_ANSWER_TYPES = {
    "schedule",
    "result",
    "numeric_value",
    "current_status",
    "forecast",
}


@dataclass(frozen=True)
class SourcePolicy:
    name: str
    category: str
    official_domains: tuple[str, ...] = field(default_factory=tuple)
    trusted_domains: tuple[str, ...] = field(default_factory=tuple)
    exclude_domains: tuple[str, ...] = DEFAULT_EXCLUDE_DOMAINS
    deterministic_answer_types: tuple[str, ...] = field(
        default_factory=lambda: tuple(sorted(DETERMINISTIC_ANSWER_TYPES))
    )

    def include_domains_for_tier(self, tier: int) -> list[str]:
        if tier <= 1:
            return dedupe_domains(self.official_domains)
        if tier == 2:
            return dedupe_domains((*self.official_domains, *self.trusted_domains))
        return []

    def to_metadata(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "officialDomains": list(self.official_domains),
            "trustedDomains": list(self.trusted_domains),
            "excludeDomains": list(self.exclude_domains),
            "deterministicAnswerTypes": list(self.deterministic_answer_types),
        }


SOURCE_POLICIES: dict[str, SourcePolicy] = {
    "sports": SourcePolicy(
        name="sports_official_broad",
        category="sports",
        official_domains=(
            "sports.or.kr",
            "kspo.or.kr",
            "olympics.com",
            "fifa.com",
            "the-afc.com",
        ),
        trusted_domains=(
            "espn.com",
            "flashscore.com",
            "sofascore.com",
            "sports.news.naver.com",
        ),
    ),
    "esports": SourcePolicy(
        name="esports_official_broad",
        category="esports",
        official_domains=(
            "lolesports.com",
            "riotgames.com",
            "op.gg",
        ),
        trusted_domains=(
            "liquipedia.net",
            "gol.gg",
            "sports.news.naver.com",
        ),
    ),
    "finance": SourcePolicy(
        name="finance_market_data",
        category="finance",
        official_domains=(
            "krx.co.kr",
            "kind.krx.co.kr",
            "sec.gov",
            "nasdaq.com",
        ),
        trusted_domains=(
            "finance.yahoo.com",
            "investing.com",
            "marketwatch.com",
            "bloomberg.com",
            "reuters.com",
        ),
    ),
    "weather": SourcePolicy(
        name="weather_official_forecast",
        category="weather",
        official_domains=(
            "weather.go.kr",
            "met.no",
            "weather.gov",
        ),
        trusted_domains=(
            "weather.com",
            "accuweather.com",
            "windy.com",
        ),
    ),
    "public_policy": SourcePolicy(
        name="public_policy_law_official",
        category="public_policy",
        official_domains=(
            "law.go.kr",
            "moleg.go.kr",
            "gov.kr",
            "korea.kr",
            "mois.go.kr",
        ),
        trusted_domains=(
            "assembly.go.kr",
            "easylaw.go.kr",
            "policy.go.kr",
            "oecd.org",
            "who.int",
        ),
        deterministic_answer_types=(
            "current_status",
            "definition",
            "how_to",
            "list",
            "numeric_value",
            "summary",
        ),
    ),
    "news": SourcePolicy(
        name="news_reputable_sources",
        category="news",
        official_domains=(),
        trusted_domains=(
            "yna.co.kr",
            "kbs.co.kr",
            "mbc.co.kr",
            "sbs.co.kr",
            "jtbc.co.kr",
            "reuters.com",
            "apnews.com",
            "bbc.com",
        ),
        deterministic_answer_types=(),
    ),
    "general": SourcePolicy(
        name="general_knowledge_reputable",
        category="general",
        official_domains=(),
        trusted_domains=(
            "britannica.com",
            "wikipedia.org",
            "khanacademy.org",
            "who.int",
            "oecd.org",
        ),
        deterministic_answer_types=(),
    ),
}


def select_source_policy(
    *,
    domain_category: str | None,
    expected_answer_type: str | None,
    language: str | None = None,
    country: str | None = None,
    topic: str | None = None,
) -> SourcePolicy:
    del language, country
    category = _normalize_category(domain_category)
    answer_type = _normalize_text(expected_answer_type)
    normalized_topic = _normalize_text(topic)

    if normalized_topic == "news":
        return SOURCE_POLICIES["news"]
    if category in {"sports", "esports", "finance", "weather"}:
        return SOURCE_POLICIES[category]
    if category in {"politics", "public_policy", "law"}:
        return SOURCE_POLICIES["public_policy"]
    if category == "international_affairs":
        return SOURCE_POLICIES["news"]
    if category == "social_issue":
        if answer_type in {"definition", "how_to", "list"}:
            return SOURCE_POLICIES["public_policy"]
        return SOURCE_POLICIES["news"]
    return SOURCE_POLICIES["general"]


def source_policy_payload(
    policy: SourcePolicy,
    *,
    tier: int,
    expected_answer_type: str | None,
) -> dict[str, Any]:
    normalized_tier = normalize_policy_tier(tier)
    include_domains = policy.include_domains_for_tier(normalized_tier)
    exclude_domains = dedupe_domains(policy.exclude_domains)
    return {
        "selectedSourcePolicy": policy.name,
        "sourcePolicyCategory": policy.category,
        "sourcePolicyTier": normalized_tier,
        "includeDomains": include_domains,
        "excludeDomains": exclude_domains,
        "includeDomainsApplied": include_domains,
        "excludeDomainsApplied": exclude_domains,
        "deterministicExtractionPreferred": requires_deterministic_extraction(
            policy,
            expected_answer_type=expected_answer_type,
        ),
    }


def requires_deterministic_extraction(
    policy: SourcePolicy,
    *,
    expected_answer_type: str | None,
) -> bool:
    answer_type = _normalize_text(expected_answer_type)
    return bool(answer_type and answer_type in set(policy.deterministic_answer_types))


def normalize_policy_tier(value: Any) -> int:
    try:
        tier = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, min(tier, 3))


def dedupe_domains(values: Any) -> list[str]:
    domains: list[str] = []
    seen: set[str] = set()
    if not isinstance(values, (list, tuple, set)):
        return domains
    for value in values:
        domain = normalize_domain(value)
        if not domain or domain in seen:
            continue
        seen.add(domain)
        domains.append(domain)
    return domains


def merge_domains(*groups: Any) -> list[str]:
    merged: list[str] = []
    for group in groups:
        merged.extend(dedupe_domains(group))
    return dedupe_domains(merged)


def normalize_domain(value: Any) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    if "://" in text:
        host = urlparse(text).netloc
    else:
        host = text.split("/", 1)[0]
    if host.startswith("www."):
        host = host[4:]
    return host.strip(".")


def url_matches_domains(url: Any, domains: Any) -> bool:
    host = normalize_domain(url)
    if not host:
        return False
    for domain in dedupe_domains(domains):
        if host == domain or host.endswith(f".{domain}"):
            return True
    return False


def filter_excluded_results(
    results: Any,
    *,
    exclude_domains: Any,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not isinstance(results, list):
        return [], []
    kept: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if url and url_matches_domains(url, exclude_domains):
            removed.append(item)
            continue
        kept.append(item)
    return kept, removed


def _normalize_category(value: str | None) -> str:
    text = _normalize_text(value)
    aliases = {
        "korean_baseball": "sports",
        "baseball": "sports",
        "football": "sports",
        "soccer": "sports",
        "stock": "finance",
        "stocks": "finance",
        "law": "law",
        "legal": "law",
        "policy": "public_policy",
        "public_policy": "public_policy",
        "news": "social_issue",
    }
    return aliases.get(text, text or "general")


def _normalize_text(value: str | None) -> str:
    return str(value or "").strip().lower()
