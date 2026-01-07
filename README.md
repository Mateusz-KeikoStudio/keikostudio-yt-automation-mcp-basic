# Keiko Studio - Automation MCP

This project provides an n8n workflow that integrates with an MCP (Model Context Protocol) server.

## Setup

### Import Workflow to n8n

The `mcp-flow.json` file can be imported directly into n8n:

1. Open your n8n instance
2. Go to Workflows → Import from File
3. Select `mcp-flow.json`

### Run with Docker Compose

To start both the MCP server and n8n services:

```bash
docker compose up
```

The services will be available at:

- n8n: http://localhost:5678
- MCP Server: http://localhost:3001
