import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List


class MarkdownService:
    @staticmethod
    def write_raw_results(path: Path, business_profile: Dict[str, Any], queries: List[str], serper_results: List[Dict[str, str]]) -> str:
        lines = [
            "# Raw Government Scheme Search Results",
            "",
            f"Generated: {datetime.now().isoformat()}",
            "",
            "## Business Profile",
            "```json",
            json.dumps(business_profile, indent=2, ensure_ascii=False),
            "```",
            "",
            "## Queries",
        ]

        for query in queries:
            lines.append(f"- {query}")

        lines.extend([
            "",
            "## Results",
        ])

        if not serper_results:
            lines.append("No results found.")
        else:
            for idx, row in enumerate(serper_results, start=1):
                lines.extend(
                    [
                        f"### {idx}. {row.get('title', '')}",
                        f"- Link: {row.get('link', '')}",
                        f"- Snippet: {row.get('snippet', '')}",
                        "",
                    ]
                )

        content = "\n".join(lines).strip() + "\n"
        path.write_text(content, encoding="utf-8")
        return content

    @staticmethod
    def write_final_report(path: Path, report_markdown: str) -> str:
        content = report_markdown.strip() + "\n"
        path.write_text(content, encoding="utf-8")
        return content
