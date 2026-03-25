from typing import Dict, List, Tuple

from config import TRUSTED_SITE_FILTERS


def build_queries(profile: Dict) -> List[str]:
    industry = (profile.get("industry") or "business").strip()
    needs = profile.get("needs") or []
    keywords = profile.get("keywords") or []

    need_text = " ".join(needs[:3]) if needs else "subsidy loan grant"
    keyword_text = " ".join(keywords[:5]) if keywords else "MSME support"
    sites = " OR ".join(TRUSTED_SITE_FILTERS)

    queries = [
        f"{industry} government scheme India {need_text} ({sites})",
        f"{industry} MSME scheme India {keyword_text} ({sites})",
        f"government subsidy India {industry} credit guarantee ({sites})",
    ]
    return queries


def best_query(queries: List[str]) -> str:
    if not queries:
        return "government scheme India site:gov.in"
    return max(queries, key=len)


def build_query_bundle(profile: Dict) -> Tuple[List[str], str]:
    queries = build_queries(profile)
    return queries, best_query(queries)
