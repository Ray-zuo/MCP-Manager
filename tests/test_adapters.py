import unittest

from mcp_installer.adapters import claude_json, render_codex_block
from mcp_installer.manifest import find_server


class AdapterTests(unittest.TestCase):
    def test_codex_stdio_toml(self):
        server = find_server("memory")
        block = render_codex_block(server)
        self.assertIn("[mcp_servers.memory]", block)
        self.assertIn('command = "npx"', block)

    def test_claude_http_json(self):
        server = find_server("github")
        payload = claude_json(server)
        self.assertEqual(payload["type"], "http")
        self.assertEqual(payload["url"], "https://api.githubcopilot.com/mcp/")


if __name__ == "__main__":
    unittest.main()
