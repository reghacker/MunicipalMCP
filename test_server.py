#!/usr/bin/env python3
"""
Test script for the MunicipalMCP server

Starts municode-mcp-server.py over stdio, the way an MCP client does, and calls
every tool against the live Municode API. Exits with code 1 if any check fails.
"""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict

from mcp import Client, StdioServerParameters

SERVER_PATH = Path(__file__).resolve().parent / "municode-mcp-server.py"

EXPECTED_TOOLS = {
    "get_states_info",
    "list_municipalities",
    "get_municipality_info",
    "get_code_structure",
    "get_code_section",
    "search_municipal_codes",
    "get_municipality_url",
}

NORFOLK = {"municipality_name": "Norfolk", "state_abbr": "VA"}
# Its tenant code can't be derived from its name, and its root node differs from Norfolk's
VIRGINIA_BEACH = {"municipality_name": "Virginia Beach", "state_abbr": "VA"}


async def call(client: Client, tool: str, arguments: Dict[str, Any]) -> str:
    """Call a tool and return its text, failing if it reports an error."""
    result = await client.call_tool(tool, arguments)
    text = result.content[0].text
    assert not result.is_error, text
    return text


def parse(text: str) -> Any:
    """Parse the JSON in a tool's output, skipping the heading line if there is one."""
    return json.loads(text if text.startswith("{") else text.split("\n\n", 1)[1])


async def check_tool_list(client: Client) -> str:
    tools = {tool.name for tool in (await client.list_tools()).tools}
    assert tools == EXPECTED_TOOLS, f"unexpected tools: {tools ^ EXPECTED_TOOLS}"
    return f"{len(tools)} tools"


async def check_help_resource(client: Client) -> str:
    resources = (await client.list_resources()).resources
    assert [str(r.uri) for r in resources] == ["municode://help"]
    text = (await client.read_resource("municode://help")).contents[0].text
    assert "Available Tools" in text
    return "help text available"


async def check_state(client: Client) -> str:
    state = parse(await call(client, "get_states_info", {"state_abbr": "VA"}))
    assert state["stateName"] == "Virginia", state
    return f"{state['stateName']} (ID: {state['stateId']})"


async def check_municipalities(client: Client) -> str:
    municipalities = parse(await call(client, "list_municipalities", {"state_abbr": "VA"}))
    assert "Norfolk" in [m["name"] for m in municipalities]
    return f"{len(municipalities)} in Virginia"


async def check_municipality_info(client: Client) -> str:
    info = parse(await call(client, "get_municipality_info", NORFOLK))
    assert info["client_info"]["baseName"] == "Norfolk", info["client_info"]
    assert info["available_products"]["codes"], "no code products"
    return f"Norfolk (ID: {info['client_info']['bisClientId']})"


async def check_code_structure(client: Client) -> str:
    norfolk = parse(await call(client, "get_code_structure", NORFOLK))
    virginia_beach = parse(await call(client, "get_code_structure", VIRGINIA_BEACH))
    assert norfolk and virginia_beach, "empty table of contents"
    assert norfolk[0]["ParentId"] != virginia_beach[0]["ParentId"], "both returned the same code"

    parent = next(node for node in norfolk if node["HasChildren"])
    children = parse(await call(client, "get_code_structure", {**NORFOLK, "node_id": parent["Id"]}))
    assert children and all(child["ParentId"] == parent["Id"] for child in children)
    return f"Norfolk {len(norfolk)} entries, Virginia Beach {len(virginia_beach)} entries"


async def check_search_and_section(client: Client) -> str:
    query = {**NORFOLK, "search_query": "crawl space ventilation", "page_size": 5}
    results = parse(await call(client, "search_municipal_codes", query))
    assert results["NumberOfHits"] > 0 and results["Hits"], "no search results"

    node_id = results["Hits"][0]["NodeId"]
    section = await call(client, "get_code_section", {**NORFOLK, "node_id": node_id})
    assert node_id in section and "Version:" in section, section[:300]
    return f"{results['NumberOfHits']} hits; read '{section.splitlines()[0]}'"


async def check_section_text(client: Client) -> str:
    fees = await call(client, "get_code_section", {
        **NORFOLK, "node_id": "COCI_CH11.1BUBURE_ARTIVIUNSTBUCO_S11.1-3FESC"
    })
    assert fees.startswith("Sec. 11.1-3."), fees[:200]
    assert "Minimum Permit Fee (Building and PME only) | $" in fees, "table row not readable"
    assert "<td" not in fees and "Local criteria" not in fees, "contains HTML or another section"

    chapter = await call(client, "get_code_section", {**NORFOLK, "node_id": "COCI_CH11.1BUBURE"})
    assert "[node_id: COCI_CH11.1BUBURE_ARTIVIUNSTBUCO]" in chapter, "chapter contents not listed"
    return f"one section, {len(fees):,} characters"


async def check_other_publication(client: Client) -> str:
    austin = {"municipality_name": "Austin", "state_abbr": "TX"}
    land_code = {**austin, "product_name": "land development code"}
    main_toc = parse(await call(client, "get_code_structure", austin))
    land_toc = parse(await call(client, "get_code_structure", land_code))
    assert main_toc and land_toc, "empty table of contents"
    assert main_toc[0]["ParentId"] != land_toc[0]["ParentId"], "product_name was ignored"

    # Search covers every publication, so a hit must open using the product it names
    query = {**austin, "search_query": "impervious cover", "page_size": 10}
    hits = parse(await call(client, "search_municipal_codes", query))["Hits"]
    hit = next(h for h in hits if h["Product"]["Name"] == "Land Development Code")
    section = await call(client, "get_code_section", {
        **austin, "product_name": hit["Product"]["Name"], "node_id": hit["NodeId"]
    })
    assert "Austin, TX - Land Development Code" in section and hit["NodeId"] in section, section[:300]

    result = await client.call_tool("get_code_structure", {**austin, "product_name": "No Such Code"})
    assert result.is_error, "unknown publication was not reported as an error"
    assert "Land Development Code" in result.content[0].text, result.content[0].text
    return f"read '{section.splitlines()[0]}' from {hit['Product']['Name']}"


async def check_url(client: Client) -> str:
    text = await call(client, "get_municipality_url", {
        "municipality_name": "Ada Township, (Kent Co.)", "state_abbr": "MI"
    })
    url = text.splitlines()[-1]
    assert url == "https://library.municode.com/mi/ada_township,_(kent_co.)/codes/code_of_ordinances", url
    return url


async def check_errors(client: Client) -> str:
    text = await call(client, "get_municipality_info", {
        "municipality_name": "Nonexistent Place", "state_abbr": "VA"
    })
    assert "not found" in text, text
    result = await client.call_tool("get_states_info", {})
    assert result.is_error, "missing argument was not reported as an error"
    return "unknown municipality and missing argument handled"


CHECKS = [
    ("Tool list", check_tool_list),
    ("Help resource", check_help_resource),
    ("State info", check_state),
    ("Municipality list", check_municipalities),
    ("Municipality info", check_municipality_info),
    ("Code structure", check_code_structure),
    ("Search and code section", check_search_and_section),
    ("Section text", check_section_text),
    ("Other publications", check_other_publication),
    ("Municipality URL", check_url),
    ("Error handling", check_errors),
]


async def main() -> int:
    """Run every check and return the number of failures."""
    failures = 0
    server = StdioServerParameters(command=sys.executable, args=[str(SERVER_PATH)])
    async with Client(server, read_timeout_seconds=60) as client:
        for name, check in CHECKS:
            try:
                print(f"✅ {name}: {await check(client)}")
            except Exception as e:
                failures += 1
                print(f"❌ {name}: {type(e).__name__}: {e}")
    print(f"\n{len(CHECKS) - failures} of {len(CHECKS)} checks passed")
    return failures


if __name__ == "__main__":
    # Windows consoles may not use UTF-8 by default
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(1 if asyncio.run(main()) else 0)
