# Local T85N skills plugin

This is a skills-only Codex plugin package with two recorded-diagnostics workflows. Its compatibility manifest follows the [OpenAI plugin packaging documentation](https://developers.openai.com/plugins/build/plugins). Both skills require a user-selected local recorded-data session.

Configure the stdio service separately using the sibling [local MCP example](../t85n-mcp.example.json). Replace the two local path placeholders and use the isolated Python environment from the repository instructions. The default profile is passive; synthetic-review restricts data access to simulated sessions. The service exposes read-only queries only. No marketplace submission, hosted server, or client installation was performed.

The repository tests validate the manifest, skill metadata and local configuration template. The actual MCP stdio server is separately exercised by the integration suite.
