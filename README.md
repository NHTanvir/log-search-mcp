# log-search-mcp: log file search for AI assistants

**log-search-mcp is an MCP server that lets Claude, Cursor and other AI assistants search large log files, group repeated errors and show what happened around a line, without pasting the log into the chat.**

```bash
pip install git+https://github.com/NHTanvir/log-search-mcp
claude mcp add log-search -- log-search-mcp
```

Then ask: *"What are the most common errors in ./app.log?"*

No dependencies, no API key, Python 3.10 or later. Works with Claude Code, Claude Desktop, Cursor and any other MCP client that runs stdio servers.

## Tools

| Tool | What it does |
|---|---|
| `search_log` | Find log lines that contain a text, ignoring case. |
| `log_levels` | Count the lines of a log by level. |
| `top_errors` | Group similar errors and rank them by how often they happen. |
| `log_context` | Show the lines around a line number. |

## Other MCP clients

```json
{ "mcpServers": { "log-search": { "command": "log-search-mcp" } } }
```

## FAQ

### Does it change anything?

No. It only reads the file you name.

### What are its limits?

It reads plain text logs, one line at a time, and cuts lines at 2,000 characters. Matching lines are sent to your AI assistant, so mind any private data in them.

## Develop

```bash
python -m unittest discover -s tests
```

MIT licensed. Early release (0.1.0): bug reports are welcome.

