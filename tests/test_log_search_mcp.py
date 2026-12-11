import tempfile
import unittest
from pathlib import Path

import log_search_mcp as m


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name

    def file(self, name, text):
        path = Path(self.folder) / name
        path.write_text(text)
        return str(path)


LOG = """2026-12-11 10:00:01 INFO started
2026-12-11 10:00:02 ERROR user 15 not found
2026-12-11 10:00:03 WARNING slow
2026-12-11 10:00:04 ERROR user 99 not found
2026-12-11 10:00:05 ERROR disk full
"""


class LogTest(Base):
    def setUp(self):
        super().setUp()
        self.log = self.file("app.log", LOG)

    def test_search(self):
        result = m.search_log(self.log, "USER", 1)
        self.assertEqual((result["total"], result["matches"][0]["line"]), (2, 2))

    def test_levels(self):
        self.assertEqual(m.log_levels(self.log), {
            "lines": 5, "levels": {"ERROR": 3, "INFO": 1, "WARN": 1}})

    def test_similar_errors_are_grouped(self):
        first = m.top_errors(self.log)[0]
        self.assertEqual((first["count"], first["first_line"], first["last_line"]), (2, 2, 4))

    def test_context(self):
        self.assertEqual([x["line"] for x in m.log_context(self.log, 3, 1)], [2, 3, 4])


class ProtocolTest(unittest.TestCase):
    def test_tools_are_listed(self):
        tools = m.handle({"id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual({tool["name"] for tool in tools}, set(m.TOOLS))

    def test_bad_arguments_are_reported(self):
        for name in m.TOOLS:
            result = m.handle({"id": 1, "method": "tools/call",
                               "params": {"name": name}})["result"]
            self.assertTrue(result["isError"])


if __name__ == "__main__":
    unittest.main()
