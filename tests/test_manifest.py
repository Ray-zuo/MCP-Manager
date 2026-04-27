import unittest

from mcp_installer.manifest import find_server, load_manifest


class ManifestTests(unittest.TestCase):
    def test_filesystem_placeholder_resolves(self):
        server = find_server("filesystem")
        resolved = server.resolved({"MCP_FS_ROOT": "C:\\Work"})
        self.assertEqual(resolved.args[-1], "C:\\Work")

    def test_unknown_server_raises(self):
        with self.assertRaises(KeyError):
            find_server("missing")

    def test_every_server_has_intro_and_recommendation(self):
        for server in load_manifest():
            self.assertTrue(server.description)
            self.assertGreaterEqual(server.recommendation, 1)
            self.assertLessEqual(server.recommendation, 5)

    def test_browser_and_office_servers_exist(self):
        ids = {server.id for server in load_manifest()}
        self.assertIn("chrome-devtools", ids)
        self.assertIn("excel", ids)
        self.assertIn("ppt-generator", ids)


if __name__ == "__main__":
    unittest.main()
