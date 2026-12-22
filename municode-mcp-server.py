#!/usr/bin/env python3
"""
Municode MCP Server

Model Context Protocol server for accessing municipal code libraries from Municode.
Provides tools to search, retrieve, and navigate municipal ordinances and codes.

Based on the unofficial Municode API documentation at:
https://sr.ht/~partytax/unofficial-municode-api-documentation/
"""

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx
from mcp.server import Server, ServerRequestContext
from mcp.types import (
    CallToolRequestParams,
    CallToolResult,
    ListResourcesResult,
    ListToolsResult,
    PaginatedRequestParams,
    ReadResourceRequestParams,
    ReadResourceResult,
    Resource,
    TextContent,
    TextResourceContents,
    Tool,
)

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Municode API base URL
MUNICODE_API_BASE = "https://api.municode.com"
MUNICODE_LIBRARY_BASE = "https://library.municode.com"
# Newer API used by the Municode library site. It replaces several routes that
# were removed from api.municode.com, and returns camelCase field names.
MUNICODE_LOCAL_API_BASE = f"{MUNICODE_LIBRARY_BASE}/localapi"


def municipality_slug(name: str) -> str:
    """Convert a municipality name to the slug used in Municode URLs."""
    return name.lower().replace(" ", "_")


class MunicodeClient:
    """HTTP client for interacting with Municode API."""
    
    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers={
                "User-Agent": "MCP-Municode-Server/1.0",
                "Accept": "application/json",
            }
        )
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
    
    async def get_states(self, state_abbr: str) -> Dict[str, Any]:
        """Get state information by abbreviation."""
        url = f"{MUNICODE_LOCAL_API_BASE}/states/get-by-slug/{quote(state_abbr.lower(), safe='')}"
        response = await self.client.get(url)
        response.raise_for_status()
        return response.json()
    
    async def get_clients_by_state(self, state_abbr: str) -> List[Dict[str, Any]]:
        """Get all Municode clients in a state."""
        url = f"{MUNICODE_API_BASE}/Clients/stateAbbr"
        params = {"stateAbbr": state_abbr}
        response = await self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    async def get_client_by_name(self, client_name: str, state_abbr: str) -> Optional[Dict[str, Any]]:
        """Get client information by name and state, or None if there is no match."""
        state = quote(state_abbr.lower(), safe="")
        slug = quote(municipality_slug(client_name), safe="")
        url = f"{MUNICODE_LOCAL_API_BASE}/organizations/get-by-slugs/{state}/{slug}"
        response = await self.client.get(url)
        if response.status_code == 404:
            # A few names in Municode end with a space, so their slugs end with "_"
            response = await self.client.get(f"{url}_")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()
    
    async def get_client_content(self, tenant_code: str) -> Dict[str, Any]:
        """Get all products a client subscribes to.
        
        The tenant code comes from get_client_by_name. It can't be derived from
        the municipality name (e.g. "va-norfolk" but "va-virginia_beach-ltc").
        """
        url = f"{MUNICODE_LOCAL_API_BASE}/organization-content/{quote(tenant_code, safe='')}"
        response = await self.client.get(url)
        response.raise_for_status()
        return response.json()
    
    async def get_product_by_name(self, client_id: int, product_name: str) -> Dict[str, Any]:
        """Get product information by client and product name."""
        url = f"{MUNICODE_API_BASE}/Products/name"
        params = {"clientId": client_id, "productName": product_name}
        response = await self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    async def get_latest_job(self, product_id: int) -> Dict[str, Any]:
        """Get the latest job (published version) of a product."""
        url = f"{MUNICODE_API_BASE}/Jobs/latest/{product_id}"
        response = await self.client.get(url)
        response.raise_for_status()
        return response.json()
    
    async def get_toc_children(self, job_id: int, product_id: int, node_id: str) -> List[Dict[str, Any]]:
        """Get children of a node in the document tree."""
        url = f"{MUNICODE_API_BASE}/codesToc/children"
        params = {
            "jobId": job_id,
            "productId": product_id,
            "nodeId": node_id
        }
        response = await self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    async def get_codes_content(self, job_id: int, product_id: int, node_id: str) -> Dict[str, Any]:
        """Get content of a specific node in the document tree."""
        url = f"{MUNICODE_API_BASE}/CodesContent"
        params = {
            "jobId": job_id,
            "productId": product_id,
            "nodeId": node_id
        }
        response = await self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    async def search_munidocs(
        self,
        client_id: int,
        search_text: str,
        page_num: int = 1,
        page_size: int = 10,
        titles_only: bool = False,
        is_advanced: bool = False
    ) -> Dict[str, Any]:
        """Search MuniDocs for a word or phrase."""
        url = f"{MUNICODE_API_BASE}/search"
        params = {
            "clientId": client_id,
            "searchText": search_text,
            "pageNum": page_num,
            "pageSize": page_size,
            "titlesOnly": titles_only,
            "isAdvanced": is_advanced,
            "isAutocomplete": False,
            "mode": "standard",
            "sort": 0,
            "fragmentSize": 200,
            "contentTypeId": "CODES",  # The API returns a 500 if this is empty
            "stateId": 0
        }
        response = await self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()


municode_client = MunicodeClient()


async def find_code_product(tenant_code: str, product_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Find one of a municipality's code products by name.
    
    Without a name, returns the main code, preferring a product with "code" in its name.
    """
    content = await municode_client.get_client_content(tenant_code)
    products = content.get("codes") or []
    if product_name:
        wanted = product_name.strip().lower()
        for product in products:
            if (product.get("publicationName") or "").strip().lower() == wanted:
                return product
        available = ", ".join(product.get("publicationName") or "Unnamed" for product in products) or "none"
        raise ValueError(f"No publication named '{product_name}'. Available publications: {available}")
    for product in products:
        if "code" in (product.get("publicationName") or "").lower():
            return product
    return products[0] if products else None


async def handle_list_tools(
    ctx: ServerRequestContext, params: Optional[PaginatedRequestParams]
) -> ListToolsResult:
    """List available tools."""
    return ListToolsResult(tools=[
        Tool(
            name="get_states_info",
            description="Get information about a US state by its abbreviation",
            input_schema={
                "type": "object",
                "properties": {
                    "state_abbr": {
                        "type": "string",
                        "description": "Two-character US state abbreviation (e.g., 'VA', 'TX', 'CA')"
                    }
                },
                "required": ["state_abbr"]
            }
        ),
        Tool(
            name="list_municipalities",
            description="List all municipalities in a state that use Municode",
            input_schema={
                "type": "object",
                "properties": {
                    "state_abbr": {
                        "type": "string",
                        "description": "Two-character US state abbreviation (e.g., 'VA', 'TX', 'CA')"
                    }
                },
                "required": ["state_abbr"]
            }
        ),
        Tool(
            name="get_municipality_info",
            description="Get detailed information about a specific municipality",
            input_schema={
                "type": "object",
                "properties": {
                    "municipality_name": {
                        "type": "string",
                        "description": "Name of the city, county, or municipality"
                    },
                    "state_abbr": {
                        "type": "string",
                        "description": "Two-character US state abbreviation"
                    }
                },
                "required": ["municipality_name", "state_abbr"]
            }
        ),
        Tool(
            name="get_code_structure",
            description="Get the table of contents structure for a municipality's code",
            input_schema={
                "type": "object",
                "properties": {
                    "municipality_name": {
                        "type": "string",
                        "description": "Name of the city, county, or municipality"
                    },
                    "state_abbr": {
                        "type": "string",
                        "description": "Two-character US state abbreviation"
                    },
                    "product_name": {
                        "type": "string",
                        "description": "Optional publication to use, e.g. 'Land Development Code' (defaults to the main code). Names are listed by get_municipality_info and in each search result's Product"
                    },
                    "node_id": {
                        "type": "string",
                        "description": "Optional specific node ID to get children for (defaults to root)"
                    }
                },
                "required": ["municipality_name", "state_abbr"]
            }
        ),
        Tool(
            name="get_code_section",
            description="Get the content of a specific section of municipal code",
            input_schema={
                "type": "object",
                "properties": {
                    "municipality_name": {
                        "type": "string",
                        "description": "Name of the city, county, or municipality"
                    },
                    "state_abbr": {
                        "type": "string",
                        "description": "Two-character US state abbreviation"
                    },
                    "product_name": {
                        "type": "string",
                        "description": "Optional publication to use, e.g. 'Land Development Code' (defaults to the main code). Names are listed by get_municipality_info and in each search result's Product"
                    },
                    "node_id": {
                        "type": "string",
                        "description": "Node ID of the specific code section to retrieve"
                    }
                },
                "required": ["municipality_name", "state_abbr", "node_id"]
            }
        ),
        Tool(
            name="search_municipal_codes",
            description="Search through all of a municipality's codes and ordinances. To open a result with get_code_section, pass its NodeId as node_id and its Product Name as product_name",
            input_schema={
                "type": "object",
                "properties": {
                    "municipality_name": {
                        "type": "string",
                        "description": "Name of the city, county, or municipality"
                    },
                    "state_abbr": {
                        "type": "string",
                        "description": "Two-character US state abbreviation"
                    },
                    "search_query": {
                        "type": "string",
                        "description": "Text to search for in the municipal codes"
                    },
                    "page_size": {
                        "type": "integer",
                        "description": "Number of results per page (default: 10)",
                        "default": 10
                    },
                    "page_number": {
                        "type": "integer",
                        "description": "Page number to retrieve (default: 1)",
                        "default": 1
                    },
                    "titles_only": {
                        "type": "boolean",
                        "description": "Search only in titles (default: false)",
                        "default": False
                    }
                },
                "required": ["municipality_name", "state_abbr", "search_query"]
            }
        ),
        Tool(
            name="get_municipality_url",
            description="Get the URL for a municipality's code library page",
            input_schema={
                "type": "object",
                "properties": {
                    "municipality_name": {
                        "type": "string",
                        "description": "Name of the city, county, or municipality"
                    },
                    "state_abbr": {
                        "type": "string",
                        "description": "Two-character US state abbreviation"
                    }
                },
                "required": ["municipality_name", "state_abbr"]
            }
        )
    ])


async def handle_call_tool(
    ctx: ServerRequestContext, params: CallToolRequestParams
) -> CallToolResult:
    """Handle tool calls."""
    try:
        return CallToolResult(content=await run_tool(params.name, params.arguments or {}))
    except KeyError as e:
        message = f"Missing argument or response field: {e.args[0]}"
    except httpx.HTTPStatusError as e:
        message = str(e)
        if e.response.headers.get("cf-mitigated") == "challenge":
            message = "Municode's bot protection (Cloudflare) blocked this request, so no data is available."
    except Exception as e:
        message = str(e)
    logger.error(f"Error in tool {params.name}: {message}")
    return CallToolResult(content=[TextContent(type="text", text=f"Error: {message}")], is_error=True)


async def run_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
    """Run a tool and return its output."""
    if name == "get_states_info":
        state_abbr = arguments["state_abbr"].upper()
        result = await municode_client.get_states(state_abbr)
        return [TextContent(type="text", text=json.dumps(result, indent=2))]
    
    elif name == "list_municipalities":
        state_abbr = arguments["state_abbr"].upper()
        clients = await municode_client.get_clients_by_state(state_abbr)
        
        # Format the output for better readability
        formatted_clients = []
        for client in clients:
            formatted_clients.append({
                "name": client.get("ClientName", "Unknown"),
                "id": client.get("ClientID"),
                "population_range": client.get("PopRangeId"),
                "classification": client.get("ClassificationId"),
                "website": client.get("Website"),
                "city": client.get("City"),
                "zip_code": client.get("ZipCode")
            })
        
        return [TextContent(
            type="text", 
            text=f"Found {len(formatted_clients)} municipalities in {state_abbr}:\n\n" + 
                 json.dumps(formatted_clients, indent=2)
        )]
    
    elif name == "get_municipality_info":
        municipality_name = arguments["municipality_name"]
        state_abbr = arguments["state_abbr"].upper()
        
        client_info = await municode_client.get_client_by_name(municipality_name, state_abbr)
        client_id = client_info.get("bisClientId") if client_info else None
        
        if not client_id:
            return [TextContent(type="text", text=f"Municipality '{municipality_name}' not found in {state_abbr}")]
        
        result = {
            "client_info": client_info,
            "available_products": await municode_client.get_client_content(client_info["tenantCode"])
        }
        
        return [TextContent(type="text", text=json.dumps(result, indent=2))]
    
    elif name == "get_code_structure":
        municipality_name = arguments["municipality_name"]
        state_abbr = arguments["state_abbr"].upper()
        node_id = arguments.get("node_id")
        
        # First get client info
        client_info = await municode_client.get_client_by_name(municipality_name, state_abbr)
        client_id = client_info.get("bisClientId") if client_info else None
        
        if not client_id:
            return [TextContent(type="text", text=f"Municipality '{municipality_name}' not found in {state_abbr}")]
        
        code_product = await find_code_product(client_info["tenantCode"], arguments.get("product_name"))
        if not code_product:
            return [TextContent(type="text", text="No code of ordinances found for this municipality")]
        
        product_id = code_product["bisProductId"]
        job_id = (await municode_client.get_latest_job(product_id))["Id"]
        
        # Get table of contents
        toc = await municode_client.get_toc_children(
            job_id, product_id, node_id or str(product_id)  # The product ID is the root node
        )
        
        return [TextContent(
            type="text",
            text=f"Code structure for {municipality_name}, {state_abbr}:\n\n" +
                 json.dumps(toc, indent=2)
        )]
    
    elif name == "get_code_section":
        municipality_name = arguments["municipality_name"]
        state_abbr = arguments["state_abbr"].upper()
        node_id = arguments["node_id"]
        
        # Get client and product info
        client_info = await municode_client.get_client_by_name(municipality_name, state_abbr)
        client_id = client_info.get("bisClientId") if client_info else None
        
        if not client_id:
            return [TextContent(type="text", text=f"Municipality '{municipality_name}' not found in {state_abbr}")]
        
        code_product = await find_code_product(client_info["tenantCode"], arguments.get("product_name"))
        if not code_product:
            return [TextContent(type="text", text="No code of ordinances found for this municipality")]
        
        product_id = code_product["bisProductId"]
        job_id = (await municode_client.get_latest_job(product_id))["Id"]
        
        # Get the content
        content = await municode_client.get_codes_content(job_id, product_id, node_id)
        
        return [TextContent(
            type="text",
            text=f"Content for node {node_id} in {municipality_name}, {state_abbr}:\n\n" +
                 json.dumps(content, indent=2)
        )]
    
    elif name == "search_municipal_codes":
        municipality_name = arguments["municipality_name"]
        state_abbr = arguments["state_abbr"].upper()
        search_query = arguments["search_query"]
        page_size = arguments.get("page_size", 10)
        page_number = arguments.get("page_number", 1)
        titles_only = arguments.get("titles_only", False)
        
        # Get client info
        client_info = await municode_client.get_client_by_name(municipality_name, state_abbr)
        client_id = client_info.get("bisClientId") if client_info else None
        
        if not client_id:
            return [TextContent(type="text", text=f"Municipality '{municipality_name}' not found in {state_abbr}")]
        
        # Perform search
        search_results = await municode_client.search_munidocs(
            client_id=client_id,
            search_text=search_query,
            page_num=page_number,
            page_size=page_size,
            titles_only=titles_only
        )
        
        return [TextContent(
            type="text",
            text=f"Search results for '{search_query}' in {municipality_name}, {state_abbr}:\n\n" +
                 json.dumps(search_results, indent=2)
        )]
    
    elif name == "get_municipality_url":
        municipality_name = arguments["municipality_name"]
        state_abbr = arguments["state_abbr"].lower()
        
        # Format the municipality name for URL (spaces to underscores, lowercase)
        formatted_name = municipality_slug(municipality_name)
        
        url = f"{MUNICODE_LIBRARY_BASE}/{state_abbr}/{formatted_name}/codes/code_of_ordinances"
        
        return [TextContent(
            type="text",
            text=f"Municode Library URL for {municipality_name}, {state_abbr.upper()}:\n{url}"
        )]
    
    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def handle_list_resources(
    ctx: ServerRequestContext, params: Optional[PaginatedRequestParams]
) -> ListResourcesResult:
    """List available resources."""
    return ListResourcesResult(resources=[
        Resource(
            uri="municode://help",
            name="Municode MCP Server Help",
            description="Documentation for using the Municode MCP server",
            mime_type="text/plain"
        )
    ])


HELP_TEXT = """
# Municode MCP Server

This server provides access to municipal codes and ordinances through the Municode digital library.

## Available Tools:

1. **get_states_info** - Get information about a US state by abbreviation
2. **list_municipalities** - List all municipalities in a state that use Municode
3. **get_municipality_info** - Get detailed information about a specific municipality
4. **get_code_structure** - Get the table of contents structure for a municipality's code
5. **get_code_section** - Get the content of a specific section of municipal code
6. **search_municipal_codes** - Search through municipal codes and ordinances
7. **get_municipality_url** - Get the URL for a municipality's code library page

## Example Usage:

1. First, list municipalities in your state:
   - Tool: list_municipalities
   - Args: {"state_abbr": "VA"}

2. Get detailed info about a municipality:
   - Tool: get_municipality_info
   - Args: {"municipality_name": "Norfolk", "state_abbr": "VA"}

3. Browse the code structure:
   - Tool: get_code_structure
   - Args: {"municipality_name": "Norfolk", "state_abbr": "VA"}

4. Search for specific topics:
   - Tool: search_municipal_codes
   - Args: {"municipality_name": "Norfolk", "state_abbr": "VA", "search_query": "zoning"}

5. Read a publication other than the main code:
   - Tool: get_code_structure
   - Args: {"municipality_name": "Austin", "state_abbr": "TX", "product_name": "Land Development Code"}

## Notes:

- State abbreviations should be 2-letter codes (VA, TX, CA, etc.)
- Municipality names should match exactly as they appear in Municode
- Some municipalities may not have all products/features available
- The API uses unofficial endpoints that may change

Based on the unofficial Municode API documentation.
"""


async def handle_read_resource(
    ctx: ServerRequestContext, params: ReadResourceRequestParams
) -> ReadResourceResult:
    """Handle resource reads."""
    if params.uri != "municode://help":
        raise ValueError(f"Unknown resource: {params.uri}")
    return ReadResourceResult(contents=[
        TextResourceContents(uri=params.uri, mime_type="text/plain", text=HELP_TEXT)
    ])


# Initialize the MCP server
server = Server(
    "municode",
    version="1.2.0",
    on_list_tools=handle_list_tools,
    on_call_tool=handle_call_tool,
    on_list_resources=handle_list_resources,
    on_read_resource=handle_read_resource,
)


async def main():
    """Run the server."""
    from mcp.server.stdio import stdio_server
    
    try:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())
    finally:
        await municode_client.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server stopped")
