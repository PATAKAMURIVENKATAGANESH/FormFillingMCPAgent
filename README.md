# AI Form Filling Agent

An intelligent multi-agent system built with Model Context Protocol (MCP) servers that automates government form filling processes. Simply tell the system what you need (like "apply for PAN card in India") and it handles research, form filling, and submission automatically.

## 🎯 Vision

This project aims to **democratize access to bureaucratic processes** by making government services more accessible through AI assistance. No more confusion about which websites to use, what documents are needed, or how to fill complex forms.

## 🏗️ Architecture

### Multi-Agent MCP System
- **Research Agent**: Researches processes, requirements, and finds official websites
- **Form Automation Agent**: Handles web automation, form filling, and document uploads  
- **Coordinator**: Orchestrates workflows and manages user interactions

### Key Features
- 🔍 **Intelligent Research**: Auto-discovers requirements and official websites
- 🤖 **Smart Automation**: Handles complex forms with OTP, uploads, multi-step flows
- 💬 **User Interaction**: Seamlessly prompts for missing info or approvals
- 🛡️ **Security First**: Proper credential handling and user consent flows
- 🔄 **Extensible**: Easy to add new government services

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Claude Desktop (for testing)
- Chrome/Chromium browser

### Installation

1. **Clone and setup:**
```bash
git clone <repository>
cd "A2A Form Filling Agent"
```

2. **Install dependencies:**
```bash
# Install the project
uv sync

# Install Playwright browsers
uv run playwright install chromium
```

3. **Environment setup:**
```bash
# Copy environment template
cp .env.example .env

# Edit .env with your settings (optional for basic testing)
```

### Development Mode

Test individual agents with MCP Inspector:

```bash
# Test Research Agent
uv run mcp dev research_agent/server.py

# Test Automation Agent  
uv run mcp dev automation_agent/server.py

# Test Coordinator
uv run mcp dev coordinator/server.py
```

### Claude Desktop Integration

Add to your Claude Desktop `config.json`:

```json
{
  "mcpServers": {
    "form-research": {
      "command": "uv",
      "args": ["run", "python", "-m", "research_agent.server"],
      "cwd": "/path/to/A2A Form Filling Agent"
    },
    "form-automation": {
      "command": "uv", 
      "args": ["run", "python", "-m", "automation_agent.server"],
      "cwd": "/path/to/A2A Form Filling Agent"
    }
  }
}
```

## 🧪 Usage Examples

### Basic Government Application
```
User: "I need to apply for a PAN card in India"

Research Agent: 
- Finds official NSDL/UTI websites
- Lists required documents (photos, address proof, etc.)
- Explains the process steps

Automation Agent:
- Opens correct application form
- Guides user through filling personal details
- Handles document uploads
- Manages OTP verification
- Submits application
```

### Advanced Multi-Step Process
```
User: "Apply for driving license in Maharashtra"

System:
- Researches learner's license requirements first
- Guides through document preparation
- Fills online application forms
- Schedules test appointments
- Tracks application status
```

## 🛠️ Development

### Project Structure
```
├── research_agent/          # Research & requirement gathering
│   ├── server.py           # Main MCP server
│   ├── tools/              # Research tools
│   └── knowledge/          # Knowledge base
├── automation_agent/       # Web automation & form filling
│   ├── server.py           # Main MCP server  
│   ├── tools/              # Automation tools
│   └── handlers/           # Site-specific handlers
├── coordinator/            # Workflow coordination
├── shared/                 # Common utilities
└── examples/               # Example implementations
```

### Adding New Services

1. **Research Component**: Add knowledge about the new service to `research_agent/knowledge/`
2. **Automation Component**: Create site-specific handlers in `automation_agent/handlers/`
3. **Testing**: Use MCP Inspector to test individual components

### Testing

```bash
# Run all tests
uv run pytest

# Test specific component
uv run pytest tests/test_research_agent.py

# Integration tests
uv run pytest tests/integration/
```

## 🔧 Configuration

### Environment Variables
```bash
# Optional: API keys for enhanced research
GOOGLE_API_KEY=your_google_api_key
SERPAPI_KEY=your_serpapi_key

# Browser settings
HEADLESS_BROWSER=false  # Set to true for headless mode
BROWSER_TIMEOUT=30000   # Page load timeout in ms

# Debug settings
DEBUG_MODE=true
LOG_LEVEL=INFO
```

### Customization

- **Research Sources**: Configure additional data sources in `research_agent/config.py`
- **Site Handlers**: Add new website handlers in `automation_agent/handlers/`
- **User Prompts**: Customize interaction flows in `coordinator/flows.py`

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📋 Roadmap

### Phase 1: Core Foundation ✅
- [x] Basic MCP server structure
- [x] Research agent with web scraping
- [x] Simple form automation with Playwright
- [x] Claude Desktop integration

### Phase 2: Enhanced Capabilities 🚧
- [ ] Advanced form detection and handling
- [ ] Document management system
- [ ] Multi-language support
- [ ] State-specific variations

### Phase 3: Production Ready 📋
- [ ] Error recovery and retry mechanisms
- [ ] Comprehensive test coverage
- [ ] Performance optimization
- [ ] Security audit and hardening

### Phase 4: Advanced Features 📋
- [ ] Machine learning for form recognition
- [ ] Voice interaction support
- [ ] Mobile app integration
- [ ] Enterprise deployment options

## ⚠️ Important Notes

- **User Consent**: All actions require explicit user approval
- **Security**: Never store credentials; always prompt when needed
- **Compliance**: Respects website terms of service and rate limits
- **Accuracy**: Information is researched but users should verify critical details

## 📜 License

MIT License - see [LICENSE](LICENSE) file for details.

## 🙋‍♂️ Support

- Create an issue for bug reports or feature requests
- Check existing issues before creating new ones
- Provide detailed information for faster resolution

---

**Disclaimer**: This tool is for educational and assistance purposes. Users are responsible for ensuring compliance with all applicable laws and website terms of service.
