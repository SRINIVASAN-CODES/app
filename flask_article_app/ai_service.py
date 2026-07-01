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
        f"You are an expert writer. Write a rich, in-depth {article_type} about the "
        f"following topic:\n\nTOPIC: {topic}\n\n"
        "REQUIREMENTS:\n"
        "- Start with a compelling title on the first line prefixed with 'TITLE: '.\n"
        "- Then leave a blank line and write the article body.\n"
        "- Aim for a LONG, detailed piece: 1200-1800 words, with 8-14 substantial paragraphs.\n"
        "- Structure the body with 3-6 subheadings using markdown '## '. Under each subheading, "
        "write 2-3 paragraphs. Include an introduction and a concluding paragraph.\n"
        "- Add engaging, CONTEXTUALLY RELEVANT emojis throughout the article. Guidelines for emojis:\n"
        "   • Place 1 emoji at the end of the title (matching the topic mood).\n"
        "   • Prefix each '## ' subheading with 1 relevant emoji, e.g. '## 🚀 The launch'.\n"
        "   • Sprinkle 1-3 emojis inside each paragraph where they naturally reinforce meaning "
        "(after key nouns, feelings, or transitions). Do NOT overuse — aim for tasteful placement.\n"
        "   • Choose emojis that match the topic tone (e.g. 🚀 🌕 👨‍🚀 for space; 📈 💡 🧠 for business; "
        "❤️ 🌱 🌍 for lifestyle). Avoid random or unrelated emojis.\n"
        "- Use clear, engaging language suitable for a general audience.\n"
        "- Where useful, add short bulleted lists using '- ' (1-2 lists max).\n"
        "- Be factually accurate; do not invent citations.\n"
        "- Do NOT include any preamble like 'Sure, here is the article'. Output ONLY the article."
    )


def generate_article(topic: str, article_type: str) -> dict:
    """Generate an article using Claude. Returns {title, content}."""
    client = _get_client()
    model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-5-20250929")

    message = client.messages.create(
        model=model,
        max_tokens=5000,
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
