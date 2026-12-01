"""stdio-мост к hosted FundingScope MCP.

Пакет ставлен ради каталогов MCP-серверов: Glama и Smithery определяют сервер по
`pyproject.toml` и точке входа, поэтому мост живёт не голым скриптом, а модулем
`fundingscope_mcp.bridge`. Зависимостей нет: только стандартная библиотека.
"""

__version__ = "1.0.0"
