"""Password reset email via Resend: sent only for registered users, never leaks, and refuses cleanly when unconfigured."""

import unittest
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import get_db
from app.api.routes import router
from app.core.config import settings
from app.db import Base
from app.models.user import User
from app.services import email as email_service

GENERIC = "If that email is registered, a reset link has been sent."


class ForgotPasswordEmailTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        factory = sessionmaker(bind=engine)
        db = factory()
        db.add(User(email="owner@example.test"))
        db.commit()
        db.close()
        api = FastAPI()
        api.include_router(router, prefix=settings.api_v1_prefix)

        def test_db():
            session = factory()
            try:
                yield session
            finally:
                session.close()

        api.dependency_overrides[get_db] = test_db
        self.client = TestClient(api)
        self.endpoint = f"{settings.api_v1_prefix}/auth/forgot-password"
        self._patches = [
            patch.object(settings, "resend_api_key", "re_test_key"),
            patch.object(settings, "email_from", "FrameNote <onboarding@resend.dev>"),
            patch.object(settings, "frontend_base_url", "https://app.example.test"),
            patch("app.services.rate_limit.check_rate_limit"),
        ]
        for item in self._patches:
            item.start()

    def tearDown(self) -> None:
        for item in self._patches:
            item.stop()
        self.client.close()

    def _resend_ok(self) -> httpx.Response:
        return httpx.Response(200, json={"id": "email_123"}, request=httpx.Request("POST", email_service.RESEND_URL))

    def test_registered_user_gets_a_reset_link_by_email(self) -> None:
        with patch("app.services.email.httpx.post", return_value=self._resend_ok()) as post:
            response = self.client.post(self.endpoint, json={"email": "Owner@Example.test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], GENERIC)
        post.assert_called_once()
        sent = post.call_args.kwargs
        self.assertEqual(sent["headers"], {"Authorization": "Bearer re_test_key"})
        self.assertEqual(sent["json"]["to"], ["owner@example.test"])
        self.assertIn("https://app.example.test/reset-password?token=", sent["json"]["text"])
        self.assertIn("https://app.example.test/reset-password?token=", sent["json"]["html"])

    def test_unknown_email_gets_the_same_answer_and_no_email(self) -> None:
        with patch("app.services.email.httpx.post") as post:
            response = self.client.post(self.endpoint, json={"email": "nobody@example.test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], GENERIC)
        post.assert_not_called()

    def test_resend_rejection_is_logged_not_shown(self) -> None:
        rejected = httpx.Response(403, json={"message": "domain not verified"}, request=httpx.Request("POST", email_service.RESEND_URL))
        with patch("app.services.email.httpx.post", return_value=rejected), self.assertLogs("framenote.email", "WARNING") as logs:
            response = self.client.post(self.endpoint, json={"email": "owner@example.test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], GENERIC)
        self.assertIn("ow***@example.test", " ".join(logs.output))  # address is masked in logs
        self.assertNotIn("owner@example.test", " ".join(logs.output))

    def test_production_without_resend_refuses_clearly(self) -> None:
        with patch.object(settings, "environment", "production"), patch.object(settings, "resend_api_key", None):
            response = self.client.post(self.endpoint, json={"email": "owner@example.test"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "Password reset email is not configured")


if __name__ == "__main__":
    unittest.main()
