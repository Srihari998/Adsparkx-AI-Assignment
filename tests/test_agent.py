import unittest
from unittest.mock import patch, MagicMock
import json

from src.conversation import ConversationContext
from src.persona_detector import PersonaDetector, PersonaDetectionResult
from src.response_generator import ResponseGenerator
from src.escalation_manager import EscalationManager

class TestConversationContext(unittest.TestCase):
    def test_add_turn_and_rolling_context(self):
        context = ConversationContext(context_window=2)
        context.add_turn("Hello", "Hi there")
        context.add_turn("Need help", "Sure, what's wrong?")
        
        self.assertEqual(len(context.history), 2)
        self.assertEqual(context.history[0]["user"], "Hello")
        
        context.add_turn("Scaling DB", "DB Scaling guide details...")
        self.assertEqual(len(context.history), 2)
        self.assertEqual(context.history[0]["user"], "Need help")
        self.assertEqual(context.history[1]["user"], "Scaling DB")
        
    def test_get_context_string(self):
        context = ConversationContext(context_window=5)
        context.add_turn("Hi", "Hello")
        expected = "Customer: Hi\nSupport Agent: Hello"
        self.assertEqual(context.get_context_string(), expected)


class TestPersonaDetector(unittest.TestCase):
    @patch('src.persona_detector.PersonaDetector.detect')
    def test_persona_detection_mocked(self, mock_detect):
        mock_detect.return_value = PersonaDetectionResult(
            persona="Technical Expert",
            sentiment="Neutral",
            confidence=0.95,
            reasoning="Uses API terms"
        )
        
        detector = PersonaDetector(provider="gemini", api_key="fake-key")
        result = detector.detect("Can you explain the API authentication failure?")
        
        self.assertEqual(result.persona, "Technical Expert")
        self.assertEqual(result.sentiment, "Neutral")
        self.assertEqual(result.confidence, 0.95)

    def test_rule_based_fallback_classification(self):
        detector = PersonaDetector(provider="gemini", api_key=None)
        
        result = detector.detect("I am getting 401 error from the API endpoints and logs show bad headers.")
        self.assertEqual(result.persona, "Technical Expert")
        
        result = detector.detect("THIS IS UNACCEPTABLE! NOTHING WORKS AND I AM GOING TO CANCEL MY ACCOUNT RIGHT NOW!!!")
        self.assertEqual(result.persona, "Frustrated User")
        self.assertEqual(result.sentiment, "Negative")
        
        result = detector.detect("How does the outage affect our operations and what is the SLA refund policy?")
        self.assertEqual(result.persona, "Business Executive")

    def test_edge_cases(self):
        detector = PersonaDetector(provider="gemini", api_key=None)
        
        result = detector.detect("")
        self.assertEqual(result.persona, "Technical Expert")
        self.assertEqual(result.confidence, 1.0)
        
        long_msg = "api " * 1000
        result = detector.detect(long_msg)
        self.assertEqual(result.persona, "Technical Expert")
        
        special_msg = "@#$%^&*()_+ API logs !!!"
        result = detector.detect(special_msg)
        self.assertEqual(result.persona, "Technical Expert")


class TestResponseGenerator(unittest.TestCase):
    def test_rule_based_fallback_response_formatting(self):
        generator = ResponseGenerator(provider="gemini", api_key=None)
        chunks = [{
            "content": "To set up SSL, configure custom records and wait 15 minutes.",
            "source": "ssl_certificates.md",
            "page": None,
            "section": "Troubleshooting",
            "confidence": 0.85
        }]
        
        response = generator.generate("How to set up SSL?", chunks, "Technical Expert")
        self.assertIn("Technical Resolution Details", response)
        self.assertIn("ssl_certificates.md", response)
        self.assertIn("Troubleshooting", response)
        
        response = generator.generate("How to set up SSL?", chunks, "Frustrated User")
        self.assertIn("completely understand how frustrating", response)
        
        response = generator.generate("How to set up SSL?", chunks, "Business Executive")
        self.assertIn("Operational Resolution Summary", response)
        self.assertIn("Business Impact & Timeline", response)


class TestEscalationManager(unittest.TestCase):
    def setUp(self):
        self.manager = EscalationManager()

    def test_frustration_scoring(self):
        score = self.manager.calculate_frustration_score("How do I build an app?", "Neutral")
        self.assertLess(score, 0.4)
        
        score = self.manager.calculate_frustration_score("THIS SYSTEM SUCKS! NOTHING WORKS AND IT IS A WASTE OF TIME!!!", "Negative")
        self.assertGreater(score, 0.7)

    def test_escalation_triggers(self):
        should_esc, reason = self.manager.check_escalation(
            "I want a refund on my invoice.", [], 0.9, [{"content": "x", "confidence": 0.9}], "Neutral"
        )
        self.assertTrue(should_esc)
        self.assertIn("refund", reason)
        
        should_esc, reason = self.manager.check_escalation(
            "How do I reset password?", [], 0.45, [{"content": "x", "confidence": 0.45}], "Neutral"
        )
        self.assertTrue(should_esc)
        self.assertIn("confidence", reason)
        
        history = [
            {"role": "user", "content": "Query 1", "metadata": {"sentiment": "Negative"}},
            {"role": "assistant", "content": "Reply 1"},
            {"role": "user", "content": "Query 2", "metadata": {"sentiment": "Negative"}},
            {"role": "assistant", "content": "Reply 2"}
        ]
        should_esc, reason = self.manager.check_escalation(
            "Query 3", history, 0.9, [{"content": "x", "confidence": 0.9}], "Negative"
        )
        self.assertTrue(should_esc)
        self.assertIn("consecutive", reason)

    def test_handoff_summary_compilation(self):
        history = [
            {"role": "user", "content": "I cannot connect my custom domain app.example.com", "metadata": {"sentiment": "Negative"}},
            {"role": "assistant", "content": "Check your DNS records."}
        ]
        retrieved = [{"source": "domain_mapping.md", "content": "Create CNAME pointing to apps..."}]
        
        summary = self.manager.generate_handoff_summary(
            "session-123", "DNS settings are still failing", "Frustrated User", 0.9, history, retrieved, [], "High frustration"
        )
        
        self.assertEqual(summary["persona"], "Frustrated User")
        self.assertTrue(any(doc["source"] == "domain_mapping.md" for doc in summary["documents_used"]))
        self.assertTrue(len(summary["attempted_steps"]) > 0)
        self.assertIn("DNS", summary["attempted_steps"][0])

if __name__ == '__main__':
    unittest.main()

