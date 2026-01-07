import json
import asyncio
import logging
from typing import Any, Dict, Optional
from mcp.server import Server
from mcp.types import Resource, Tool, TextContent
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import Response, StreamingResponse
from starlette.requests import Request
import uvicorn

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize the MCP server
mcp_server = Server("EmployeeDataMCP")

# Fake employee data
EMPLOYEES = [
    {"id": 1, "name": "Alice Johnson", "role": "Engineer", "department": "R&D"},
    {"id": 2, "name": "Bob Smith", "role": "Product Manager", "department": "Product"},
    {"id": 3, "name": "Charlie Lee", "role": "Designer", "department": "UX"},
]

logger.info(f"Loaded {len(EMPLOYEES)} employees")

# List available resources
@mcp_server.list_resources()
async def list_resources() -> list[Resource]:
    """List all available employee resources."""
    logger.info("Listing resources")
    return [
        Resource(
            uri=f"employee://{e['id']}",
            name=f"Employee {e['id']}: {e['name']}",
            mimeType="application/json",
            description=f"{e['name']} — {e['role']} in {e['department']}"
        )
        for e in EMPLOYEES
    ]

# Read a specific resource
@mcp_server.read_resource()
async def read_resource(uri: str) -> str:
    """Read employee data by URI."""
    logger.info(f"Reading resource: {uri}")
    if not uri.startswith("employee://"):
        raise ValueError(f"Unknown resource: {uri}")
    
    employee_id = int(uri.split("://")[1])
    for e in EMPLOYEES:
        if e["id"] == employee_id:
            return json.dumps(e, indent=2)
    
    raise ValueError(f"Employee not found: {employee_id}")

# List available tools
@mcp_server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available tools."""
    logger.info("Listing tools")
    return [
        Tool(
            name="get_employee",
            description="Get employee details by ID",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {
                        "type": "integer",
                        "description": "Employee ID"
                    }
                },
                "required": ["id"]
            }
        ),
        Tool(
            name="search_employees",
            description="Search employees by department or role",
            inputSchema={
                "type": "object",
                "properties": {
                    "department": {
                        "type": "string",
                        "description": "Department name (optional)"
                    },
                    "role": {
                        "type": "string",
                        "description": "Role name (optional)"
                    }
                }
            }
        ),
        Tool(
            name="list_all_employees",
            description="Get a list of all employees",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        )
    ]

# Handle tool calls
@mcp_server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Execute tool calls."""
    logger.info(f"Calling tool: {name} with arguments: {arguments}")
    
    if name == "get_employee":
        employee_id = arguments.get("id")
        for e in EMPLOYEES:
            if e["id"] == employee_id:
                return [
                    TextContent(
                        type="text",
                        text=json.dumps(e, indent=2)
                    )
                ]
        return [
            TextContent(
                type="text",
                text=json.dumps({"error": "Employee not found"})
            )
        ]
    
    elif name == "search_employees":
        department = arguments.get("department")
        role = arguments.get("role")
        
        results = EMPLOYEES
        if department:
            results = [e for e in results if e["department"].lower() == department.lower()]
        if role:
            results = [e for e in results if e["role"].lower() == role.lower()]
        
        return [
            TextContent(
                type="text",
                text=json.dumps(results, indent=2)
            )
        ]
    
    elif name == "list_all_employees":
        return [
            TextContent(
                type="text",
                text=json.dumps(EMPLOYEES, indent=2)
            )
        ]
    
    raise ValueError(f"Unknown tool: {name}")

# MCP HTTP streaming endpoint
async def mcp_endpoint(request: Request):
    """Handle MCP protocol over HTTP streaming."""
    logger.info(f"MCP request received: {request.method}")
    
    if request.method == "POST":
        try:
            body = await request.json()
            logger.info(f"Request body: {json.dumps(body, indent=2)}")
            
            method = body.get("method")
            params = body.get("params", {})
            msg_id = body.get("id")
            
            response = {
                "jsonrpc": "2.0",
                "id": msg_id
            }
            
            # Handle initialize
            if method == "initialize":
                logger.info("Handling initialize request")
                response["result"] = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "resources": {},
                        "tools": {}
                    },
                    "serverInfo": {
                        "name": "EmployeeDataMCP",
                        "version": "0.1.0"
                    }
                }
            
            # Handle tools/list
            elif method == "tools/list":
                logger.info("Handling tools/list request")
                tools = await list_tools()
                response["result"] = {
                    "tools": [
                        {
                            "name": t.name,
                            "description": t.description,
                            "inputSchema": t.inputSchema
                        }
                        for t in tools
                    ]
                }
            
            # Handle tools/call
            elif method == "tools/call":
                logger.info("Handling tools/call request")
                tool_name = params.get("name")
                arguments = params.get("arguments", {})
                result = await call_tool(tool_name, arguments)
                response["result"] = {
                    "content": [
                        {"type": r.type, "text": r.text}
                        for r in result
                    ]
                }
            
            # Handle resources/list
            elif method == "resources/list":
                logger.info("Handling resources/list request")
                resources = await list_resources()
                response["result"] = {
                    "resources": [
                        {
                            "uri": r.uri,
                            "name": r.name,
                            "mimeType": r.mimeType,
                            "description": r.description
                        }
                        for r in resources
                    ]
                }
            
            # Handle resources/read
            elif method == "resources/read":
                logger.info("Handling resources/read request")
                uri = params.get("uri")
                content = await read_resource(uri)
                response["result"] = {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "application/json",
                            "text": content
                        }
                    ]
                }
            
            # Handle notifications (no response needed)
            elif "notification" in method or method == "notifications/initialized":
                logger.info(f"Received notification: {method}")
                return Response(status_code=204)
            
            # Unknown method
            else:
                logger.warning(f"Unknown method: {method}")
                response["error"] = {
                    "code": -32601,
                    "message": f"Method not found: {method}"
                }
            
            logger.info(f"Sending response: {json.dumps(response, indent=2)}")
            return Response(
                content=json.dumps(response),
                media_type="application/json",
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Methods": "POST, OPTIONS",
                    "Access-Control-Allow-Headers": "Content-Type"
                }
            )
            
        except Exception as e:
            logger.error(f"Error handling request: {e}", exc_info=True)
            error_response = {
                "jsonrpc": "2.0",
                "id": body.get("id") if 'body' in locals() else None,
                "error": {
                    "code": -32603,
                    "message": str(e)
                }
            }
            return Response(
                content=json.dumps(error_response),
                media_type="application/json",
                status_code=500
            )
    
    # Handle OPTIONS for CORS
    elif request.method == "OPTIONS":
        return Response(
            status_code=204,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type"
            }
        )
    
    else:
        return Response(
            content=json.dumps({"error": "Method not allowed"}),
            status_code=405,
            media_type="application/json"
        )

# Health check endpoint
async def health_check(request):
    """Health check endpoint."""
    return Response(
        content=json.dumps({
            "status": "healthy",
            "server": "EmployeeDataMCP",
            "version": "0.1.0",
            "protocol": "MCP HTTP",
            "employees_count": len(EMPLOYEES)
        }),
        media_type="application/json"
    )

# Root endpoint
async def root(request):
    """Root endpoint with server info."""
    return Response(
        content=json.dumps({
            "name": "EmployeeDataMCP",
            "version": "0.1.0",
            "protocol": "MCP over HTTP",
            "transport": "HTTP POST",
            "endpoint": "/mcp",
            "health": "/health",
            "tools": ["get_employee", "search_employees", "list_all_employees"]
        }),
        media_type="application/json"
    )

# Create Starlette app
app = Starlette(
    routes=[
        Route("/", endpoint=root, methods=["GET"]),
        Route("/health", endpoint=health_check, methods=["GET"]),
        Route("/mcp", endpoint=mcp_endpoint, methods=["POST", "OPTIONS"]),
    ]
)

if __name__ == "__main__":
    logger.info("="*50)
    logger.info("MCP Server Starting")
    logger.info("Protocol: MCP over HTTP (POST)")
    logger.info("Host: 0.0.0.0")
    logger.info("Port: 3001")
    logger.info("Endpoint: /mcp")
    logger.info("="*50)
    
    try:
        uvicorn.run(
            app, 
            host="0.0.0.0", 
            port=3001,
            log_level="info"
        )
    except Exception as e:
        logger.error(f"Failed to start server: {e}", exc_info=True)
