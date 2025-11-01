# AI Form Filling Agent - MCP Server Project

This project implements an intelligent form filling system using Model Context Protocol (MCP) servers. The system takes natural language requests (like "I need to apply for a PAN card in India") and automates the entire process from research to form completion.

## Architecture

**Multi-Agent MCP System:**
- **Research Agent MCP Server**: Handles knowledge retrieval, process research, and requirement gathering
- **Form Automation MCP Server**: Handles web automation, form filling, and document upload
- **Coordinator Agent**: Orchestrates workflow between research and automation agents

**Technology Stack:**
- Python with MCP SDK for server implementation
- Playwright for web automation
- Structured data exchange between agents
- Claude Desktop integration for user interaction

## Core Capabilities

1. **Intelligent Research**: Automatically research government processes, requirements, and official websites
2. **Dynamic Form Automation**: Handle complex forms with OTP verification, document uploads, and multi-step workflows
3. **User Interaction**: Seamlessly prompt users for missing information, credentials, or approvals
4. **Error Handling**: Robust handling of edge cases, website changes, and form variations

## Project Structure

- `research_agent/` - MCP server for process research and requirement gathering
- `automation_agent/` - MCP server for web automation and form filling
- `coordinator/` - Main coordination logic and workflow management
- `shared/` - Common utilities, types, and data models
- `examples/` - Sample implementations and test cases

## Development Guidelines

- Use FastMCP for rapid development and testing
- Implement proper error handling and user consent flows
- Follow MCP protocol specifications for tool definitions
- Maintain security best practices for credential handling
- Focus on extensibility for new government services

## Getting Started

1. Install dependencies: `uv add mcp playwright beautifulsoup4 requests pydantic`
2. Install Playwright browsers: `playwright install`
3. Run research agent: `uv run mcp dev research_agent/server.py`
4. Run automation agent: `uv run mcp dev automation_agent/server.py`
5. Test with Claude Desktop using the provided configuration

This system democratizes access to bureaucratic processes by making government services more accessible through AI assistance.
