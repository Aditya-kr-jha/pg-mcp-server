"""
SQL cleaner and validator for LLM-generated SQL output.

Strips markdown formatting, comments, and extraneous text that LLMs
commonly wrap around SQL, then delegates safety validation to the
existing QueryExecutor.
"""

import re
import logging

from app.db.executor import QueryExecutor

logger = logging.getLogger(__name__)

# Regex to match markdown code blocks: ```sql ... ``` or ``` ... ```
_MARKDOWN_BLOCK_RE = re.compile(
    r"```(?:sql)?\s*\n?(.*?)\n?\s*```",
    re.DOTALL | re.IGNORECASE,
)

# Single-line SQL comments
_LINE_COMMENT_RE = re.compile(r"--.*$", re.MULTILINE)

# Block comments
_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)

# Locate the first SELECT or WITH keyword (case-insensitive)
_FIRST_SELECT_RE = re.compile(r"\b(SELECT|WITH)\b", re.IGNORECASE)


def clean_and_validate_sql(raw_sql: str) -> str:
    """
    Clean LLM-generated SQL and validate it for safe execution.

    Processing steps:
      1. Strip markdown code-block wrappers (```sql ... ```)
      2. Remove any text before the first SELECT / WITH keyword
      3. Remove SQL comments (-- single-line and /* block */)
      4. Strip trailing semicolons
      5. Delegate to QueryExecutor.validate() for safety checks
      6. Raise ValueError if nothing valid remains

    Args:
        raw_sql: Raw SQL string, possibly wrapped in markdown.

    Returns:
        Cleaned, validated SQL string ready for execution.

    Raises:
        ValueError: If no valid SELECT is found or SQL is empty after cleaning.
    """
    if not raw_sql or not raw_sql.strip():
        raise ValueError("Received empty SQL from LLM")

    sql = raw_sql

    # 1. Strip markdown code blocks
    md_match = _MARKDOWN_BLOCK_RE.search(sql)
    if md_match:
        sql = md_match.group(1)

    # 2. Remove text before the first SELECT / WITH
    kw_match = _FIRST_SELECT_RE.search(sql)
    if kw_match:
        sql = sql[kw_match.start() :]
    else:
        raise ValueError(
            f"No SELECT or WITH keyword found in LLM output: {raw_sql[:200]}"
        )

    # 3. Remove SQL comments
    sql = _LINE_COMMENT_RE.sub("", sql)
    sql = _BLOCK_COMMENT_RE.sub("", sql)

    # 4. Normalise whitespace and strip trailing semicolons
    sql = " ".join(sql.split())
    sql = sql.rstrip(";").strip()

    # 5. Final emptiness check
    if not sql:
        raise ValueError("SQL is empty after cleaning")

    # 6. Safety validation via the existing executor guard-rails
    QueryExecutor.validate(sql)

    logger.debug("Cleaned SQL: %s", sql[:200])
    return sql
