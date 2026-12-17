import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from Backend import AIProvider


class AIProviderTests(unittest.TestCase):
    def setUp(self):
        AIProvider._groq_client = None
        AIProvider._cohere_client = None
        AIProvider._groq_initialized = True
        AIProvider._cohere_initialized = True
        AIProvider.GROQ_API_KEY = "test-groq-key"
        AIProvider.COHERE_API_KEY = "test-cohere-key"

        self.groq = Mock()
        self.groq.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Groq answer"))]
        )
        self.cohere = Mock()
        self.cohere.chat.return_value = SimpleNamespace(text="Cohere answer")
        AIProvider._groq_client = self.groq
        AIProvider._cohere_client = self.cohere

    def test_groq_success_does_not_call_fallback(self):
        result = AIProvider.generate_text([{"role": "user", "content": "hello"}])

        self.assertEqual(result.text, "Groq answer")
        self.assertEqual(result.provider, "Groq")
        self.groq.chat.completions.create.assert_called_once()
        self.cohere.chat.assert_not_called()

    def test_http_401_uses_cohere_after_exactly_one_groq_request(self):
        self.groq.chat.completions.create.side_effect = Exception("unauthorized")
        self.groq.chat.completions.create.side_effect.status_code = 401

        result = AIProvider.generate_text([{"role": "user", "content": "hello"}])

        self.assertEqual(result.text, "Cohere answer")
        self.assertEqual(result.provider, "Cohere")
        self.groq.chat.completions.create.assert_called_once()
        self.cohere.chat.assert_called_once()

    def test_temporary_groq_failure_switches_to_cohere(self):
        self.groq.chat.completions.create.side_effect = ConnectionError("offline")

        result = AIProvider.generate_text([{"role": "user", "content": "hello"}])

        self.assertEqual(result.provider, "Cohere")
        self.groq.chat.completions.create.assert_called_once()
        self.cohere.chat.assert_called_once()

    def test_both_providers_failing_returns_safe_error(self):
        self.groq.chat.completions.create.side_effect = ConnectionError("offline")
        self.cohere.chat.side_effect = RuntimeError("unavailable")

        with self.assertRaises(AIProvider.AIProviderError) as raised:
            AIProvider.generate_text([{"role": "user", "content": "hello"}])

        self.assertIn("Cohere fallback is unavailable", str(raised.exception))
        self.assertNotIn("test-groq-key", str(raised.exception))
        self.groq.chat.completions.create.assert_called_once()
        self.cohere.chat.assert_called_once()

    def test_groq_client_disables_sdk_retries(self):
        AIProvider._groq_client = None
        AIProvider._groq_initialized = False

        with patch.object(AIProvider, "Groq", return_value=self.groq) as factory:
            self.assertIs(AIProvider.get_groq_client(), self.groq)

        factory.assert_called_once_with(api_key="test-groq-key", max_retries=0)


if __name__ == "__main__":
    unittest.main()
