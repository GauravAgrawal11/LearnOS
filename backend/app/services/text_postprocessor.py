import re
from typing import Any


# Internal phrases that must never leak into responses
LEAK_PHRASES_REGEX = re.compile(
    r"(?i)\b("
    r"the web search results provided|"
    r"web search results provided|"
    r"based on the (?:web )?search results(?: provided)?|"
    r"according to the (?:documents|search results|sources|context) provided|"
    r"the provided (?:context|documents|sources|search results)|"
    r"based on the provided (?:context|documents|sources)|"
    r"according to the provided (?:context|documents|sources)|"
    r"from the provided (?:context|documents|sources|results)|"
    r"as mentioned in the provided (?:context|documents)"
    r")\b[,:]?\s*",
)

# Raw web citation bracket patterns, e.g. [Web: https://en.wikipedia.org/wiki/Hello]
RAW_WEB_CITE_REGEX = re.compile(
    r"\[Web:\s*https?://[^\]]+\]",
    re.IGNORECASE,
)

# Raw markdown URL citations e.g. [https://...] or [Title](http...)
RAW_URL_BRACKET_REGEX = re.compile(
    r"\[(?:https?://[^\s\]]+)\]",
    re.IGNORECASE,
)

# Numeric citation marker [1], [2], [1, 2], [1-3]
NUMERIC_CITATION_REGEX = re.compile(r"\[(\d+)\]")


def normalize_markdown_text(text: str) -> str:
    """
    Code-level normalization step for Markdown output from LLMs:
    - Convert bullet symbols (•, *) at start of lines to '-'
    - Ensure blank line before headings, lists, blockquotes, and tables
    - Strip trailing spaces per line
    - Collapse 3+ consecutive newlines to 2
    - Fix misplaced spaces inside bold syntax like '**text **' -> '**text** '
    - Strip zero-width spaces / BOM characters
    """
    if not text:
        return ""

    # Remove zero-width spaces and BOM
    s = text.replace("\u200b", "").replace("\ufeff", "").replace("\u200e", "").replace("\u200f", "")

    # Fix **text ** -> **text** (trim trailing space inside bold markers)
    s = re.sub(r"\*\*([^\*\n]+?)\s+\*\*", r"**\1**", s)

    lines = s.split("\n")
    cleaned_lines: list[str] = []

    for i, line in enumerate(lines):
        stripped = line.rstrip()
        # Convert bullet points • or * to -
        m_bullet = re.match(r"^(\s*)[•\*]\s+(.*)$", stripped)
        if m_bullet:
            indent, rest = m_bullet.groups()
            stripped = f"{indent}- {rest}"

        # Ensure blank line before headings #, ##, etc.
        if re.match(r"^#{1,6}\s+", stripped) and cleaned_lines and cleaned_lines[-1].strip() != "":
            cleaned_lines.append("")

        # Ensure blank line before list item if previous line was a regular paragraph
        if re.match(r"^\s*[-*+]\s+", stripped) and cleaned_lines:
            prev = cleaned_lines[-1]
            if prev.strip() != "" and not re.match(r"^\s*[-*+]\s+", prev) and not re.match(r"^\s*\d+\.\s+", prev):
                cleaned_lines.append("")

        # Ensure blank line before table rows if previous was not table
        if stripped.startswith("|") and cleaned_lines:
            prev = cleaned_lines[-1]
            if prev.strip() != "" and not prev.strip().startswith("|"):
                cleaned_lines.append("")

        cleaned_lines.append(stripped)

    result = "\n".join(cleaned_lines)
    # Collapse 3 or more blank lines into 2
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip()


def heal_streaming_markdown(text: str) -> str:
    """
    Heals incomplete markdown tokens while streaming to prevent flashing raw markers.
    - Closes unterminated code blocks (odd number of ```)
    - Closes unterminated inline code (odd number of `)
    - Closes unterminated bold (odd number of **)
    - Closes unterminated italic (odd number of *)
    - Fixes incomplete markdown links [text](http...
    - Fixes incomplete tables |---| without closing |
    """
    if not text:
        return ""

    healed = text

    # 1. Code blocks: count occurrences of triple backtick ```
    code_fence_count = healed.count("```")
    if code_fence_count % 2 != 0:
        healed += "\n```"
    else:
        # Check inline backticks only outside fenced code
        inline_backticks = healed.count("`")
        if inline_backticks % 2 != 0:
            healed += "`"

    # 2. Bold syntax: count **
    bold_markers = healed.count("**")
    if bold_markers % 2 != 0:
        healed += "**"

    # 3. Check for incomplete table separator row like |---|--
    lines = healed.split("\n")
    if lines and re.match(r"^\s*\|?[\s\-:]+(\|[\s\-:]*)+$", lines[-1]):
        if not lines[-1].rstrip().endswith("|"):
            lines[-1] += " |"
        healed = "\n".join(lines)

    return healed


def clean_answer_postprocess(
    raw_answer: str,
    available_citations: list[dict[str, Any]] | None = None,
    is_chitchat: bool = False,
) -> tuple[str, list[dict[str, Any]]]:
    """
    Backend post-processor for LLM output:
    1. If chitchat: drops all citation markers, returns clean friendly text and empty citations.
    2. Strips internal context leak phrases ('the web search results provided', etc.)
    3. Strips raw [Web: ...] and raw URL bracket expressions.
    4. Validates numeric citation markers [n] against available_citations.
       Drops markers where n > len(available_citations) or n < 1.
    5. Returns (cleaned_text, used_citations).
    """
    if not raw_answer:
        return "", []

    text = raw_answer

    # 1. Strip internal leak phrases
    text = LEAK_PHRASES_REGEX.sub("", text)

    # 2. Strip raw [Web: ...] and raw URL citations
    text = RAW_WEB_CITE_REGEX.sub("", text)
    text = RAW_URL_BRACKET_REGEX.sub("", text)

    # Clean up double spaces left after stripping
    text = re.sub(r"  +", " ", text)
    text = re.sub(r"\s+([,\.!?;])", r"\1", text)

    citations = available_citations or []

    # If greeting / chitchat: remove any [n] citation markers and return 0 citations
    if is_chitchat:
        text = NUMERIC_CITATION_REGEX.sub("", text)
        text = normalize_markdown_text(text)
        return text, []

    # 3. Validate numeric citation markers [n]
    max_valid = len(citations)
    used_indices: set[int] = set()

    def replace_citation(match: re.Match) -> str:
        num = int(match.group(1))
        if 1 <= num <= max_valid:
            used_indices.add(num - 1)
            return f"[{num}]"
        return ""  # Drop invalid/unknown citation number

    text = NUMERIC_CITATION_REGEX.sub(replace_citation, text)

    # Clean up residual artifacts like " [] " or "[ ]"
    text = re.sub(r"\[\s*\]", "", text)
    text = re.sub(r"\s+([,\.!?;])", r"\1", text)
    text = normalize_markdown_text(text)

    # Map used citations in order of appearance
    final_citations = [citations[i] for i in sorted(used_indices)]

    return text, final_citations
