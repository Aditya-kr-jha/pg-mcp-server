"""
LangChain-powered natural-language-to-SQL pipeline.

Converts plain-English questions into safe, executable PostgreSQL
SELECT statements using a schema-aware LLM prompt.
"""

import logging

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.config import settings
from app.db.introspection import get_schema_description
from app.intelligence.validator import clean_and_validate_sql

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Prompt Template
# ─────────────────────────────────────────────────────────────────────────────

_SYSTEM_TEMPLATE = """\
You are a PostgreSQL SQL expert. Your ONLY job is to convert the user's
natural-language question into a single, correct PostgreSQL SELECT statement.

STRICT RULES — follow every one:
1. Return ONLY the raw SQL query. No explanations, no markdown, no commentary.
2. ONLY SELECT statements are allowed. Never write INSERT, UPDATE, DELETE, DROP,
   CREATE, ALTER, TRUNCATE, or any other data-modifying statement.
3. ALWAYS include a LIMIT clause (default LIMIT 100 unless the question implies
   a specific count).
4. Use explicit column names instead of SELECT * whenever possible.
5. Use proper JOINs with ON conditions — never implicit comma joins.
6. Use table and column aliases to keep the query readable.
7. Use aggregate functions (COUNT, SUM, AVG, MIN, MAX) with GROUP BY when the
   question asks for totals, averages, rankings, or summaries.
8. Handle NULLs properly with COALESCE or IS NOT NULL where appropriate.
9. Use ORDER BY when the question implies ranking, sorting, or "top/bottom N".
10. Qualify column names with table aliases when joining multiple tables.

DATABASE SCHEMA:
{schema}

Remember: return ONLY the SQL query, nothing else."""

_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", _SYSTEM_TEMPLATE),
        ("human", "{question}"),
    ]
)


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────


async def nl_to_sql(question: str) -> str:
    """
    Convert a natural-language question into a validated PostgreSQL SELECT.

    Pipeline:
      1. Check NL-to-SQL cache (Redis, if available)
      2. Fetch the database schema description
      3. Invoke the LLM via LangChain Runnable chain
      4. Clean and validate the generated SQL
      5. Cache the mapping for future calls
      6. Return the clean SQL string

    Args:
        question: Plain-English question about the database.

    Returns:
        Validated SQL SELECT string.

    Raises:
        ValueError: If the LLM produces invalid or unsafe SQL.
    """
    # Lazy import to avoid circular dependency at module load time
    from app.cache.redis_cache import RedisCache  # noqa: E402

    # 1. Check cache
    cached_sql = await RedisCache.get_nl_sql(question)
    if cached_sql is not None:
        logger.info("NL-to-SQL cache hit for question: %s", question[:120])
        return cached_sql

    # 2. Get schema
    schema = await get_schema_description()

    # 3. Build the LLM chain
    llm = ChatOpenAI(
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        api_key=settings.openai_api_key.get_secret_value(),
    )

    chain = _prompt | llm | StrOutputParser()

    # 4. Invoke
    raw_sql = await chain.ainvoke({"question": question, "schema": schema})

    # 5. Clean & validate
    clean_sql = clean_and_validate_sql(raw_sql)

    logger.info(
        "NL-to-SQL generated | question=%s | sql=%s",
        question[:120],
        clean_sql[:200],
    )

    # 6. Cache the result
    await RedisCache.set_nl_sql(question, clean_sql)

    return clean_sql
