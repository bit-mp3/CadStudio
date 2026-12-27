"""A closing WebView may cancel a preview request after the draft is saved."""
import unittest
from unittest.mock import Mock

import server


def request():
    handler = object.__new__(server.Handler)
    handler.request_version = "HTTP/1.1"
    handler.requestline = "POST /api/ventilation/balance HTTP/1.1"
    handler.close_connection = False
    handler.wfile = Mock()
    return handler


class ResponseTests(unittest.TestCase):
    def test_disconnect_while_sending_headers_or_body(self):
        for error in (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            for failed in (1, 2):
                with self.subTest(error=error, write=failed):
                    handler = request()
                    handler.wfile.write.side_effect = [None] * (failed - 1) + [error()]
                    handler.send_json({"value": 38.75})
                    self.assertTrue(handler.close_connection)
                    self.assertEqual(handler.wfile.write.call_count, failed)

    def test_other_io_errors_are_not_suppressed(self):
        handler = request()
        handler.wfile.write.side_effect = [None, OSError(28, "disk full")]
        with self.assertRaises(OSError) as caught:
            handler.send_json({"value": 38.75})
        self.assertEqual(caught.exception.errno, 28)

    def test_connected_view_gets_one_complete_response(self):
        handler = request()
        handler.respond(200, b"example", "application/pdf", sheet_count=3)
        head, body = handler.wfile.write.call_args_list
        self.assertIn(b"Content-Length: 7\r\n", head.args[0])
        self.assertIn(b"X-Sheet-Count: 3\r\n", head.args[0])
        self.assertEqual(body.args[0], b"example")
        self.assertFalse(handler.close_connection)
