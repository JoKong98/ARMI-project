from __future__ import annotations

from app.search_source_policy import select_source_policy, source_policy_payload


def test_source_policies_are_limited_to_configured_search_domains() -> None:
    cases = [
        ("sports", "SPORTS", "site:flashscore.co.kr", ["flashscore.co.kr"]),
        ("esports", "SPORTS", "site:flashscore.co.kr", ["flashscore.co.kr"]),
        ("finance", "FINANCE", "site:finance.naver.com", ["finance.naver.com"]),
        ("weather", "WEATHER", "site:weather.go.kr", ["weather.go.kr"]),
        ("politics", "NEWS", "site:news.naver.com", ["news.naver.com"]),
        ("social_issue", "NEWS", "site:news.naver.com", ["news.naver.com"]),
        ("international_affairs", "NEWS", "site:news.naver.com", ["news.naver.com"]),
        (
            "entertainment",
            "ENTERTAINMENT",
            "site:entertain.naver.com OR site:m.entertain.naver.com",
            ["entertain.naver.com", "m.entertain.naver.com"],
        ),
        ("general", "GENERAL_KNOWLEDGE", "", []),
    ]

    for category, search_domain, query_prefix, include_domains in cases:
        policy = select_source_policy(
            domain_category=category,
            expected_answer_type=None,
        )
        payload = source_policy_payload(policy, tier=1, expected_answer_type=None)

        assert payload["searchDomain"] == search_domain
        assert payload["queryPrefix"] == query_prefix
        assert payload["includeDomains"] == include_domains


def test_news_topic_overrides_entertainment_to_news_naver() -> None:
    policy = select_source_policy(
        domain_category="entertainment",
        expected_answer_type="summary",
        topic="news",
    )

    payload = source_policy_payload(policy, tier=1, expected_answer_type="summary")

    assert payload["searchDomain"] == "NEWS"
    assert payload["queryPrefix"] == "site:news.naver.com"
    assert payload["includeDomains"] == ["news.naver.com"]
