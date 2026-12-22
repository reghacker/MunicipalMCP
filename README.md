# MunicipalMCP

A Model Context Protocol (MCP) server for accessing municipal codes and ordinances from the Municode digital library. This server provides programmatic access to municipal legal documents including city ordinances, zoning codes, and other local regulations for thousands of municipalities across the United States.

## 🏛️ Overview

Municode hosts municipal codes for thousands of cities and counties across the United States. This MCP server leverages the unofficial Municode API to provide structured access to this valuable public information through a standardized MCP interface.

### Features

- 🏛️ **Municipal Discovery**: Find municipalities by state
- 📜 **Code Navigation**: Browse municipal code structures 
- 🔍 **Search Capabilities**: Search through ordinances and codes
- 📋 **Content Retrieval**: Get specific code sections and content
- 🌐 **URL Generation**: Generate direct links to municipal codes
- 🔗 **MCP Integration**: Works with any MCP-compatible client

## 🚀 Quick Start

### Installation

Requires Python 3.11 or later. The dependencies include version 2 of the `mcp` package (2.4 or later).

1. **Clone the repository:**
   ```bash
   git clone https://github.com/reghacker/MunicipalMCP.git
   cd MunicipalMCP
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Test the server:**
   ```bash
   python3 test_server.py
   ```
   This starts the real server, calls every tool against the live Municode API, and should end with `11 of 11 checks passed`. If you see a message about bot protection, see [Limitations](#️-limitations).

On Windows, use `python` instead of `python3`.

### Adding to MCP Clients

Municode's bot protection (Cloudflare) accepts or blocks a request based on its TLS handshake, which depends on the OpenSSL version your Python was built with, not on the Python version itself. In testing (December 2026, Linux), the same code and the same network gave:

| Python's OpenSSL | Result |
|---|---|
| 3.5.5 | Works |
| 3.0.2, 3.0.11 | Blocked (HTTP 403) |

Versions in between were not tested. To see which one your Python has:

```bash
python3 -c "import ssl; print(ssl.OPENSSL_VERSION)"
```

Changing the user agent or slowing requests down does not get a blocked Python through.

#### Recommended: launch with uv

[uv](https://docs.astral.sh/uv/) downloads its own Python, which comes with a recent OpenSSL, and installs the dependencies for you, so the Python already on your machine doesn't matter. Install uv, then check that it works:

```bash
uv run --no-project --python 3.12 --with-requirements requirements.txt python test_server.py
```

This should end with `11 of 11 checks passed`. The configurations below start the server the same way. Replace `/path/to/MunicipalMCP` with the folder you cloned into.

If your client can't find `uv`, give its full path as the command (e.g. `C:\\Users\\you\\.local\\bin\\uv.exe` in JSON).

#### Claude Code
```bash
claude mcp add --scope user municode -- uv run --no-project --python 3.12 --with-requirements /path/to/MunicipalMCP/requirements.txt python /path/to/MunicipalMCP/municode-mcp-server.py
```

Then start a new session to use the tools.

#### Warp Terminal
Create or update your MCP configuration file at `~/.config/mcp/mcp.json`:

```json
{
  "mcpServers": {
    "municode": {
      "command": "uv",
      "args": [
        "run", "--no-project", "--python", "3.12",
        "--with-requirements", "/path/to/MunicipalMCP/requirements.txt",
        "python", "/path/to/MunicipalMCP/municode-mcp-server.py"
      ],
      "description": "Access municipal codes and ordinances from Municode digital library"
    }
  }
}
```

#### Claude Desktop App
Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "municode": {
      "command": "uv",
      "args": [
        "run", "--no-project", "--python", "3.12",
        "--with-requirements", "/path/to/MunicipalMCP/requirements.txt",
        "python", "/path/to/MunicipalMCP/municode-mcp-server.py"
      ]
    }
  }
}
```

#### Without uv

If `python3 test_server.py` passes with your own Python, you can use it directly. For example, in Claude Code:

```bash
claude mcp add --scope user municode -- python3 /path/to/MunicipalMCP/municode-mcp-server.py
```

In a JSON configuration, set `"command"` to `"python3"` and `"args"` to `["/path/to/MunicipalMCP/municode-mcp-server.py"]`. If you have more than one Python installed, give the full path of the one that passed the test (e.g. `C:\\Python315\\python.exe` in JSON) instead of `python3`.

## 🛠️ Available Tools

### 1. `get_states_info`
Get information about a US state by its abbreviation.
- **Parameters**: `state_abbr` (string) - Two-character state abbreviation

### 2. `list_municipalities` 
List all municipalities in a state that use Municode.
- **Parameters**: `state_abbr` (string) - Two-character state abbreviation

### 3. `get_municipality_info`
Get detailed information about a specific municipality.
- **Parameters**: 
  - `municipality_name` (string) - Name of the municipality
  - `state_abbr` (string) - Two-character state abbreviation

### 4. `get_code_structure`
Get one level of the table of contents for a municipality's code. Pass an entry's `Id` as `node_id` to see what's under it.
- **Parameters**: 
  - `municipality_name` (string) - Name of the municipality
  - `state_abbr` (string) - Two-character state abbreviation
  - `product_name` (string, optional) - Publication to use, e.g. `Land Development Code` (defaults to the main code)
  - `node_id` (string, optional) - Node ID to list the children of (defaults to the top level of that municipality's code)

### 5. `get_code_section`
Get the text of one section of municipal code, with its version and a link. For a chapter or article, it also lists the sections inside.
- **Parameters**: 
  - `municipality_name` (string) - Name of the municipality
  - `state_abbr` (string) - Two-character state abbreviation
  - `product_name` (string, optional) - Publication to use, e.g. `Land Development Code` (defaults to the main code)
  - `node_id` (string) - Node ID of the code section, from `get_code_structure` or `search_municipal_codes`

### 6. `search_municipal_codes`
Search through all of a municipality's codes and ordinances. Each result's `Product` says which publication it's in; pass that name as `product_name` to open it with `get_code_section`.
- **Parameters**: 
  - `municipality_name` (string) - Name of the municipality
  - `state_abbr` (string) - Two-character state abbreviation
  - `search_query` (string) - Text to search for
  - `page_size` (integer, optional) - Results per page (default: 10)
  - `page_number` (integer, optional) - Page number (default: 1)
  - `titles_only` (boolean, optional) - Search only titles (default: false)

### 7. `get_municipality_url`
Get the URL for a municipality's code library page.
- **Parameters**: 
  - `municipality_name` (string) - Name of the municipality
  - `state_abbr` (string) - Two-character state abbreviation

## 📝 Example Usage

### Basic Municipal Research
```
User: "List all municipalities in Virginia that use Municode"
Tool: list_municipalities({"state_abbr": "VA"})

User: "Get information about Norfolk, Virginia"
Tool: get_municipality_info({"municipality_name": "Norfolk", "state_abbr": "VA"})

User: "What's the structure of Norfolk's municipal code?"
Tool: get_code_structure({"municipality_name": "Norfolk", "state_abbr": "VA"})
```

### Searching Municipal Codes
```
User: "Search Norfolk VA municipal codes for zoning ordinances"
Tool: search_municipal_codes({
  "municipality_name": "Norfolk", 
  "state_abbr": "VA", 
  "search_query": "zoning"
})

User: "Find building code requirements for crawl space ventilation in Norfolk"
Tool: search_municipal_codes({
  "municipality_name": "Norfolk", 
  "state_abbr": "VA", 
  "search_query": "crawl space ventilation"
})
```

### Reading Other Publications
```
User: "Show me the structure of Austin's Land Development Code"
Tool: get_code_structure({
  "municipality_name": "Austin", 
  "state_abbr": "TX", 
  "product_name": "Land Development Code"
})
```

## 🏗️ Use Cases

### Urban Planning & Development
- Compare zoning ordinances across municipalities
- Research building code requirements
- Analyze development regulations and procedures

### Legal & Compliance Research
- Find relevant municipal ordinances for compliance
- Research local law requirements
- Cross-reference regulations across jurisdictions

### Academic & Policy Research
- Study municipal governance structures
- Analyze regulatory patterns across regions
- Research evolution of local laws

### Civic Engagement
- Understand local regulations affecting residents
- Prepare for city council meetings
- Research municipal procedures and policies

## ⚙️ Technical Details

### API Integration
This server uses two unofficial Municode APIs, because some routes in the older one no longer exist:

| API | Used for |
|---|---|
| `api.municode.com` | Listing municipalities, code structure, section content, search |
| `library.municode.com/localapi` | State info, municipality info, available products |

They name fields differently: the first returns names like `ClientName`, the second names like `baseName`.

### Data Structure
Municipal codes are organized hierarchically:
```
State → Municipality → Products → Sections → Content
```

Each municipality may have multiple products (Code of Ordinances, Zoning Ordinance, etc.), each with its own hierarchical structure. The code structure and section tools use the municipality's main code (the first product with "code" in its name) unless you pass a `product_name`. `get_municipality_info` lists the available products.

## ⚠️ Limitations

- Uses unofficial API endpoints that may change
- Not all municipalities have all features available
- Some content may be in PDF format and not searchable via API
- Rate limiting may apply to API requests
- Municode's bot protection (Cloudflare) blocks requests from some environments, including some Python installations. The tools report this when it happens.
- Municipality names must match Municode's spelling and punctuation, e.g. `Ada Township, (Kent Co.)`. Capitalization doesn't matter. Use `list_municipalities` to find the exact name.
- Search covers codes only, not other document types

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

### Development Setup
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Based on the [unofficial Municode API documentation](https://sr.ht/~partytax/unofficial-municode-api-documentation/) by ~partytax
- Forked and updated from [MunicipalMCP](https://github.com/Skatterbrainz/MunicipalMCP) by ~Skatterbrainz to MCP version 2.4.0.
- Municode and CivicPlus for providing public access to municipal code information
- The MCP community for developing the Model Context Protocol standard

## ⚖️ Legal Notice

This is an unofficial tool created to provide programmatic access to publicly available municipal code information. It is not affiliated with or endorsed by Municode or CivicPlus. Always verify critical legal information with official sources and respect Municode's terms of service.

---

**Made with ❤️ for civic transparency and accessibility**
