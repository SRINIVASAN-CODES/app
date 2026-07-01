"""Claude Sonnet 4.5 article generation service."""
import os
from anthropic import Anthropic

_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to your .env file. "
                "Get one at https://console.anthropic.com/"
            )
        _client = Anthropic(api_key=api_key)
    return _client


ARTICLE_TYPES = [
    "Blog Post",
    "News Article",
    "Tutorial",
    "How-To Guide",
    "Opinion / Editorial",
    "Product Review",
    "Research Summary",
    "Listicle",
    "Case Study",
    "Story / Narrative",
]


def _build_prompt(topic: str, article_type: str) -> str:
    return (
        f"You are an expert writer. Write a high-quality {article_type} about the "
        f"following topic:\n\nTOPIC: {topic}\n\n"
        "REQUIREMENTS:\n"
        "- Start with a compelling title on the first line prefixed with 'TITLE: '.\n"
        "- Then leave a blank line and write the article body.\n"
        "- Use clear, engaging language suitable for a general audience.\n"
        "- Structure with short paragraphs and, where helpful, subheadings using markdown '## '.\n"
        "- Aim for 500-900 words.\n"
        "- Be factually accurate; do not invent citations.\n"
        "- Do NOT include any preamble like 'Sure, here is the article'. Output only the article."
    )


def generate_article(topic: str, article_type: str) -> dict:
    """Generate an article using Claude. Returns {title, content}."""
    client = _get_client()
    model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-5-20250929")

    message = client.messages.create(
        model=model,
        max_tokens=2500,
        messages=[{"role": "user", "content": _build_prompt(topic, article_type)}],
    )

    raw = "".join(block.text for block in message.content if getattr(block, "type", "") == "text").strip()

    # Parse title
    title = topic
    body = raw
    if raw.upper().startswith("TITLE:"):
        first_line, _, rest = raw.partition("\n")
        title = first_line.split(":", 1)[1].strip()
        body = rest.strip()

    return {"title": title, "content": body}
