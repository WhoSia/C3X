import http.client
import json
import unittest
from unittest.mock import patch, Mock
from c3x_assistant_llm import LocalOllama

class LocalOllamaTests(unittest.TestCase):
    def test_valid_and_invalid_responses(self):
        cases = [
            ({"done":True,"response":"analysis"}, True),
            ([], False),
            ({"done":False,"response":"partial"}, False),
            ({"done":True,"response":" "}, False),
            ({"done":True,"response":"draft","error":"failure"}, False),
            ({"response":"missing done"}, False),
        ]
        for body, ok in cases:
            with self.subTest(body=body), patch("c3x_assistant_llm.http.client.HTTPConnection") as factory:
                conn = factory.return_value
                conn.getresponse.return_value = Mock(status=200)
                conn.getresponse.return_value.read.return_value = json.dumps(body).encode()
                if ok:
                    self.assertEqual(LocalOllama("fixture")("prompt"),"analysis")
                else:
                    with self.assertRaises(RuntimeError):
                        LocalOllama("fixture")("prompt")
                conn.close.assert_called_once()
                factory.assert_called_once_with("127.0.0.1",11434,timeout=120)

    def test_protocol_failure_closes_connection(self):
        with patch("c3x_assistant_llm.http.client.HTTPConnection") as factory:
            conn = factory.return_value
            conn.getresponse.side_effect = http.client.BadStatusLine("invalid")
            with self.assertRaises(RuntimeError):
                LocalOllama("fixture")("prompt")
            conn.close.assert_called_once()

    def test_invalid_configuration(self):
        for value in (None, 2, " ", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                LocalOllama(value)

if __name__ == "__main__":
    unittest.main()
