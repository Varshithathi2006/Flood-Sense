from unittest import TestCase
from unittest.mock import patch
import os
import secrets
from report_generation.llm_engine import FloodLLMEngine


class RemoteTests(TestCase):
    @patch("urllib.request.urlopen", side_effect=AssertionError("no network"))
    @patch.object(FloodLLMEngine, "_call_groq_api")
    def test_requires_both(self, api, transport):
        fake = secrets.token_hex()
        for env in ({}, {"GROQ_API_KEY": fake}, {"FLOODSENSE_REMOTE": "groq"}):
            with patch.dict(os.environ, env, clear=True):
                FloodLLMEngine("groq").generate_grounded_report({}, [])
                api.assert_not_called()
        with patch.dict(os.environ, GROQ_API_KEY=fake, FLOODSENSE_REMOTE="groq", clear=True):
            FloodLLMEngine("offline").generate_grounded_report({}, [])
            api.assert_not_called()
            engine = FloodLLMEngine()
            self.assertTrue(engine.api_key == fake)
            api.return_value = {"incident_report":{"prioritized_actions":[{"citation":"unsupported"}]}}
            report = engine.generate_grounded_report({}, [])
            self.assertNotIn("unsupported", str(report))
            api.assert_called_once()
        transport.assert_not_called()
