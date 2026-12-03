"""Fixed-template alert text: fallback when Gemini (write_alert_text) is not available.

Same signature as SPEC.md section 5. Builds the text with a fixed template,
so it never fails and never invents numbers.
"""


def template_alert_text(summary: dict) -> str:
    return (
        f"{summary['sector_name']}: {summary['n_failed']} de {summary['n_reviews']} "
        f"columnas revisadas con «{summary['point_name']}» en rojo. "
        f"{summary['recommendation']}"
    )


async def write_alert_text(summary: dict) -> str:
    return template_alert_text(summary)
