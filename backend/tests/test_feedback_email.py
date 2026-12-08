"""Owner email for new feedback: only when FEEDBACK_NOTIFY_EMAIL is set, comment escaped, replies go to the sender."""

import unittest
from unittest.mock import MagicMock, patch

from app.core.config import settings
from app.services import email as email_service


class FeedbackEmailTests(unittest.TestCase):
    def _send(self):
        return email_service.send_feedback_notification(
            rating=4, rating_label="Good", comment="Love it <script>x</script>\nMore please",
            sender_name="Sam Lee", sender_email="sam@example.test",
        )

    def test_not_sent_without_notify_address(self) -> None:
        with patch.object(settings, "feedback_notify_email", None), patch("app.services.email.httpx.post") as post:
            self.assertFalse(self._send())
        post.assert_not_called()

    def test_sends_escaped_email_with_reply_to_sender(self) -> None:
        with patch.object(settings, "feedback_notify_email", "owner@example.test"), \
             patch.object(settings, "resend_api_key", "re_test"), \
             patch("app.services.email.httpx.post", return_value=MagicMock(status_code=200)) as post:
            self.assertTrue(self._send())
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["to"], ["owner@example.test"])
        self.assertEqual(body["reply_to"], "sam@example.test")
        self.assertIn("4/5", body["subject"])
        self.assertIn("&lt;script&gt;", body["html"])
        self.assertNotIn("<script>", body["html"])
        self.assertIn("More please", body["text"])

    def test_contact_message_email_goes_to_owner_with_reply_to_sender(self) -> None:
        with patch.object(settings, "feedback_notify_email", "owner@example.test"), \
             patch.object(settings, "resend_api_key", "re_test"), \
             patch("app.services.email.httpx.post", return_value=MagicMock(status_code=200)) as post:
            sent = email_service.send_contact_notification(
                topic_label="Billing & License Inquiries", message="Refund <b>please</b>",
                sender_name="Rohith", sender_email="rohith@example.test",
            )
        self.assertTrue(sent)
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["reply_to"], "rohith@example.test")
        self.assertIn("Rohith", body["subject"])
        self.assertIn("&amp; License", body["html"])
        self.assertIn("&lt;b&gt;please", body["html"])

    def test_contact_message_not_emailed_without_notify_address(self) -> None:
        with patch.object(settings, "feedback_notify_email", None), patch("app.services.email.httpx.post") as post:
            self.assertFalse(email_service.send_contact_notification("General", "Hi", "A", "a@example.test"))
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
