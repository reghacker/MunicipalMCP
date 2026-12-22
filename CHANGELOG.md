# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- README: "Adding to MCP Clients" explains that Municode's bot protection blocks Pythons built with an older OpenSSL, and recommends launching the server with uv

## [1.3.0] - 2026-12-22

### Changed
- `get_code_section` returns readable text with the version and a link, instead of raw JSON and HTML

### Fixed
- `get_code_section` returning a whole chapter when asked for one section

## [1.2.0] - 2026-12-21

### Added
- Optional `product_name` for `get_code_structure` and `get_code_section`, to use publications other than the main code

### Fixed
- Search results from other publications could not be opened

## [1.1.0] - 2026-12-21

### Changed
- Migrated to version 2 of the `mcp` package (`mcp>=2.4,<3`), which requires Python 3.11+
- `get_states_info` and `get_municipality_info` return the field names of Municode's newer API (e.g. `stateName`, `bisClientId`)
- Failed tool calls are now marked as errors
- `test_server.py` runs the real server through an MCP client and exits with code 1 on failure

### Fixed
- Replaced Municode API routes that no longer exist (`/States/abbr`, `/Clients/name`, `/ClientContent`)
- Search failing with a 500 error
- `get_code_structure` defaulting to Norfolk's root node for every municipality
- Municipalities with a comma in their name not being found

## [1.0.0] - 2024-12-04

### Added
- Initial release of MunicipalMCP server
- 7 MCP tools for accessing municipal codes:
  - `get_states_info` - Get US state information
  - `list_municipalities` - List municipalities by state
  - `get_municipality_info` - Get municipality details
  - `get_code_structure` - Browse code structure
  - `get_code_section` - Get specific code content
  - `search_municipal_codes` - Search municipal codes
  - `get_municipality_url` - Generate direct URLs
- Support for thousands of municipalities across the US
- Full-text search capabilities
- MCP resource for help documentation
- Comprehensive test suite
- MIT License

### Technical Details
- Built on Model Context Protocol (MCP) standard
- Uses unofficial Municode API endpoints
- Supports Python 3.8+
- Dependencies: httpx, mcp, pydantic
- Robust error handling and logging
- JSON-based configuration

### Documentation
- Complete README with installation and usage instructions
- Example MCP configurations for various clients
- Comprehensive tool documentation
- Use case examples and workflows
- Technical implementation details