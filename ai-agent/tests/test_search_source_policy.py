from __future__ import annotations

from app.search_source_policy import select_source_policy, source_policy_payload


def test_source_policies_are_limited_to_configured_search_domains() -> None:
    sports_domains = [
        "flashscore.co.kr",
        "koreabaseball.com",
        "m.koreabaseball.com",
        "sports.news.naver.com",
        "m.sports.naver.com",
    ]
    esports_domains = [
        "flashscore.co.kr",
        "lolesports.com",
        "lck.co.kr",
        "game.naver.com",
    ]
    finance_domains = [
        "finance.naver.com",
        "m.stock.naver.com",
        "data.krx.co.kr",
        "kind.krx.co.kr",
        "dart.fss.or.kr",
        "ecos.bok.or.kr",
    ]
    weather_domains = ["weather.go.kr", "data.kma.go.kr", "airkorea.or.kr"]
    news_domains = [
        "news.naver.com",
        "n.news.naver.com",
        "yna.co.kr",
        "news.kbs.co.kr",
        "imnews.imbc.com",
        "sbs.co.kr",
        "ytn.co.kr",
    ]
    policy_domains = ["law.go.kr", "moleg.go.kr", "gov.kr", "korea.kr", "policy.go.kr"]
    entertainment_domains = [
        "entertain.naver.com",
        "m.entertain.naver.com",
        "kobis.or.kr",
        "kmdb.or.kr",
    ]
    cases = [
        ("sports", "SPORTS", sports_domains),
        ("esports", "SPORTS", esports_domains),
        ("finance", "FINANCE", finance_domains),
        ("weather", "WEATHER", weather_domains),
        ("politics", "NEWS", news_domains),
        ("social_issue", "NEWS", news_domains),
        ("international_affairs", "NEWS", news_domains),
        ("public_policy", "GENERAL_KNOWLEDGE", policy_domains),
        ("law", "GENERAL_KNOWLEDGE", policy_domains),
        (
            "entertainment",
            "ENTERTAINMENT",
            entertainment_domains,
        ),
        ("general", "GENERAL_KNOWLEDGE", []),
    ]

    for category, search_domain, include_domains in cases:
        policy = select_source_policy(
            domain_category=category,
            expected_answer_type=None,
        )
        payload = source_policy_payload(policy, tier=1, expected_answer_type=None)

        assert payload["searchDomain"] == search_domain
        assert "queryPrefix" not in payload
        assert payload["includeDomains"] == include_domains


def test_news_topic_overrides_entertainment_to_news_naver() -> None:
    policy = select_source_policy(
        domain_category="entertainment",
        expected_answer_type="summary",
        topic="news",
    )

    payload = source_policy_payload(policy, tier=1, expected_answer_type="summary")

    assert payload["searchDomain"] == "NEWS"
    assert "queryPrefix" not in payload
    assert payload["includeDomains"] == [
        "news.naver.com",
        "n.news.naver.com",
        "yna.co.kr",
        "news.kbs.co.kr",
        "imnews.imbc.com",
        "sbs.co.kr",
        "ytn.co.kr",
    ]


def test_source_policy_tier_three_relaxes_include_domains() -> None:
    policy = select_source_policy(
        domain_category="esports",
        expected_answer_type="schedule",
    )

    tier_two = source_policy_payload(policy, tier=2, expected_answer_type="schedule")
    tier_three = source_policy_payload(policy, tier=3, expected_answer_type="schedule")

    assert "sports.news.naver.com" in tier_two["includeDomains"]
    assert tier_three["includeDomains"] == []
    assert tier_three["excludeDomains"]
