"""stdio bridge to the hosted FundingScope MCP server.

The package exists for MCP catalogs: Glama and Smithery identify a server by its
`pyproject.toml` and entry point, so the bridge lives as the module
`fundingscope_mcp.bridge` rather than a bare script. No dependencies: stdlib only.
"""

__version__ = "1.0.0"
