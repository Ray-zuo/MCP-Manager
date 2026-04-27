import unittest

from mcp_installer.manifest import find_server


class ManifestTests(unittest.TestCase):
    def test_filesystem_placeholder_resolves(self):
        server = find_server("filesystem")
        resolved = server.resolved({"MCP_FS_ROOT": "C:\\Work"})
        self.assertEqual(resolved.args[-1], "C:\\Work")

    def test_unknown_server_raises(self):
        with self.assertRaises(KeyError):
            find_server("missing")


if __name__ == "__main__":
    unittest.main()
