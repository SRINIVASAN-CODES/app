"""Claude Sonnet 4.5 article generation service.

Produces clean, sanitized HTML using ONLY a strict whitelist of tags:
<h1>, <h2>, <h3>, <p>, <ul>, <ol>, <li>, <strong>, <em>.
"""
import os
import re
from anthropic import Anthropic
import bleach

_client = None

# Strict tag whitelist per product spec
ALLOWED_TAGS = ["h1", "h2", "h3", "p", "ul", "ol", "li", "strong", "em"]
ALLOWED_ATTRS: dict = {}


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


SYSTEM_PROMPT = (
    "You are a professional writer. Your job is to generate high-quality, original, "
    "well-structured, and easy-to-read articles on ANY topic provided by the user.\n\n"
    "INSTRUCTIONS:\n"
    "- Accept any topic without restrictions unless it involves harmful or illegal content.\n"
    "- Create informative, factual, and engaging articles.\n"
    "- Generate unique content instead of copying existing articles.\n"
    "- Use simple English that is easy to understand.\n"
    "- Organize the article with proper headings and subheadings.\n"
    "- Include an introduction, body, and conclusion.\n"
    "- If the topic is a question, answer it completely in article format.\n"
    "- If the user provides only a title or keyword, infer the context and generate a complete article.\n"
    "- Maintain a professional tone unless another tone is requested.\n"
    "- Avoid repeating the same information.\n"
    "- Produce SEO-friendly content with meaningful headings.\n"
    "- Do not mention that the article was written by AI.\n\n"
    "OUTPUT FORMAT (STRICT):\n"
    "- Return the output in clean HTML format using ONLY these tags:\n"
    "  <h1>, <h2>, <h3>, <p>, <ul>, <ol>, <li>, <strong>, <em>.\n"
    "- Start with a single <h1> containing the article title.\n"
    "- Follow with an introduction <p>, then multiple <h2>/<h3> sections each with <p>s "
    "  and where helpful <ul>/<ol>, ending with a conclusion <p>.\n"
    "- Do NOT include <html>, <body>, <head>, <script>, <style>, images, links, or any other tag.\n"
    "- Do NOT include any HTML attributes (no class, id, style, etc.).\n"
    "- Do NOT wrap the output in markdown code fences (```html) or add any preamble.\n"
    "- Aim for a substantial, detailed piece (roughly 900-1600 words)."
)


def _build_user_prompt(topic: str, article_type: str) -> str:
    return (
        f"USER INPUT: {topic}\n"
        f"REQUESTED FORMAT: {article_type}\n\n"
        "Generate the article now, following the OUTPUT FORMAT rules exactly."
    )


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:html|HTML)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def sanitize_html(html: str) -> str:
    """Public helper: run any HTML through the strict tag whitelist."""
    if not html:
        return ""
    return bleach.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, strip=True).strip()


def generate_article(topic: str, article_type: str) -> dict:
    """Generate an article using Claude. Returns {title, content} where content is sanitized HTML."""
    client = _get_client()
    model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-5-20250929")

    message = client.messages.create(
        model=model,
        max_tokens=5000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _build_user_prompt(topic, article_type)}],
    )

    raw = "".join(
        block.text for block in message.content if getattr(block, "type", "") == "text"
    )
    raw = _strip_code_fences(raw)

    # Sanitize to the whitelisted tags only
    clean = sanitize_html(raw)

    # Extract title from first <h1>, then remove it from the body
    title = topic
    body = clean
    h1_match = re.search(r"<h1[^>]*>(.*?)</h1>", clean, flags=re.IGNORECASE | re.DOTALL)
    if h1_match:
        title = re.sub(r"<[^>]+>", "", h1_match.group(1)).strip() or topic
        body = re.sub(
            r"<h1[^>]*>.*?</h1>", "", clean, count=1, flags=re.IGNORECASE | re.DOTALL
        ).strip()

    # If model produced no HTML tags at all, wrap in <p>
    if body and "<" not in body:
        body = "<p>" + body.replace("\n\n", "</p><p>").replace("\n", "<br/>") + "</p>"
        body = sanitize_html(body)

    return {"title": title, "content": body}
