import io
import json
import socket
import unittest
from unittest import mock
from urllib.error import HTTPError

from app import task_analysis

URL = "https://generativelanguage.googleapis.com/v1beta/models/primary-model:generateContent"


class _Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _ok(payload: dict) -> _Response:
    return _Response(json.dumps(payload).encode("utf-8"))


def _http_error(code: int) -> HTTPError:
    return HTTPError(URL, code, "error", {}, io.BytesIO(json.dumps({"error": {"status": str(code)}}).encode("utf-8")))


class GeminiFallbackTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.object(task_analysis, "FALLBACK_MODELS", ["backup-model"])
        patcher.start()
        self.addCleanup(patcher.stop)

    def _models_called(self, urlopen: mock.Mock) -> list[str]:
        return [call.args[0].full_url.split("/models/")[1].split(":")[0] for call in urlopen.call_args_list]

    def test_overloaded_primary_falls_back_to_the_next_model(self) -> None:
        with mock.patch.object(task_analysis, "urlopen", side_effect=[_http_error(503), _ok({"answer": 1})]) as urlopen:
            status, payload = task_analysis._gemini_request(URL, "key", {"contents": []})
        self.assertEqual((status, payload), (200, {"answer": 1}))
        self.assertEqual(self._models_called(urlopen), ["primary-model", "backup-model"])

    def test_timeout_falls_back_to_the_next_model(self) -> None:
        with mock.patch.object(task_analysis, "urlopen", side_effect=[socket.timeout("slow"), _ok({"answer": 2})]) as urlopen:
            status, payload = task_analysis._gemini_request(URL, "key", {"contents": []})
        self.assertEqual((status, payload), (200, {"answer": 2}))
        self.assertEqual(self._models_called(urlopen), ["primary-model", "backup-model"])

    def test_client_errors_are_returned_without_retrying(self) -> None:
        with mock.patch.object(task_analysis, "urlopen", side_effect=[_http_error(400)]) as urlopen:
            status, _ = task_analysis._gemini_request(URL, "key", {"contents": []})
        self.assertEqual(status, 400)
        self.assertEqual(self._models_called(urlopen), ["primary-model"])

    def test_all_models_failing_returns_the_last_provider_error(self) -> None:
        with mock.patch.object(task_analysis, "urlopen", side_effect=[_http_error(503), _http_error(429)]) as urlopen:
            status, payload = task_analysis._gemini_request(URL, "key", {"contents": []})
        self.assertEqual(status, 429)
        self.assertEqual(payload["error"]["status"], "429")
        self.assertEqual(self._models_called(urlopen), ["primary-model", "backup-model"])


if __name__ == "__main__":
    unittest.main()
