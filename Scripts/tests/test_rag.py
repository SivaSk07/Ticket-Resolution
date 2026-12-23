import pytest
from app.rag import search_articles

CASES = [
    ("hi i cant log in, think my password expired", "account_password_reset.md"),
    ("vpn keeps saying connection failed", "network_vpn_failure.md"),
    ("outlook not syncing new mails since morning", "email_not_syncing.md"),
    ("printer on 3rd floor says offline", "printer_offline.md"),
    ("need to install zoom on my laptop", "software_install_request.md"),
]

@pytest.mark.integration
def test_correct_article_in_top_3():
    hits = 0
    for query, expected in CASES:
        sources = [h["source"] for h in search_articles(query, k=3)]
        hits += expected in sources
    assert hits >= 4