from __future__ import annotations

from app.search_source_policy import select_source_policy, source_policy_payload


def test_source_policies_are_limited_to_configured_crawl_roots() -> None:
    cases = [
        ("sports", "https://www.flashscore.co.kr/", ["flashscore.co.kr"]),
        ("esports", "https://www.flashscore.co.kr/", ["flashscore.co.kr"]),
        ("finance", "https://finance.naver.com/", ["finance.naver.com"]),
        ("weather", "https://www.weather.go.kr/w/index.do", ["weather.go.kr"]),
        ("politics", "https://news.naver.com/", ["news.naver.com"]),
        ("social_issue", "https://news.naver.com/", ["news.naver.com"]),
        ("international_affairs", "https://news.naver.com/", ["news.naver.com"]),
        ("entertainment", "https://m.entertain.naver.com/home", ["m.entertain.naver.com"]),
        ("general", "https://www.google.com/", ["google.com"]),
    ]

    for category, crawl_root, include_domains in cases:
        policy = select_source_policy(
            domain_category=category,
            expected_answer_type=None,
        )
        payload = source_policy_payload(policy, tier=1, expected_answer_type=None)

        assert payload["crawlRootUrls"] == [crawl_root]
        assert payload["includeDomains"] == include_domains


def test_news_topic_overrides_entertainment_to_news_naver() -> None:
    policy = select_source_policy(
        domain_category="entertainment",
        expected_answer_type="summary",
        topic="news",
    )

    payload = source_policy_payload(policy, tier=1, expected_answer_type="summary")

    assert payload["crawlRootUrls"] == ["https://news.naver.com/"]
    assert payload["includeDomains"] == ["news.naver.com"]
