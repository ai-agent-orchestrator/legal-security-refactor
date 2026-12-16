"""L-09 configuration, startup, and provider construction checks; no requests."""
import os
import unittest
from decimal import Decimal
from unittest.mock import AsyncMock, Mock, patch

from pydantic import ValidationError

from app.clients.llm_client import FakeLlmClient, OpenAiLlmClient
from app.core.config import Settings
from app.main import create_app
from app.security.decisions import SecurityError


BASE_URL = "https://inference.local/v1"


def settings(**overrides):
    with patch.dict(os.environ, {}, clear=True):
        return Settings(_env_file=None, **overrides)


class RealModelPathTests(unittest.IsolatedAsyncioTestCase):
    async def test_default_is_fake_and_a_values(self):
        config = settings()
        self.assertIs(config.fake_llm, True)
        self.assertIsNone(config.openai_base_url)
        self.assertEqual(config.generation_concurrent, 2)
        self.assertEqual(config.generation_waiters, 4)
        self.assertEqual(config.generation_wait_seconds, 0.5)
        self.assertEqual(config.openai_timeout_seconds, 30)
        self.assertEqual(config.generation_timeout_seconds, 30)
        application = create_app(config)
        with patch("app.clients.llm_client.AsyncOpenAI") as constructor:
            async with application.router.lifespan_context(application):
                self.assertIsInstance(application.state.llm_client, FakeLlmClient)
            constructor.assert_not_called()

    def test_base_url_must_be_inference_local(self):
        self.assertEqual(settings(openai_base_url=BASE_URL).openai_base_url, BASE_URL)
        for url in (
            "http://inference.local/v1",
            "https://example.invalid/v1",
            "https://inference.local.example.invalid/v1",
            "https://not-inference.local/v1",
            "https://inference.local@example.invalid/v1",
            "https://inference.local:443/v1",
            "https://inference.local",
        ):
            with self.subTest(url=url), self.assertRaises(ValidationError) as error:
                settings(openai_base_url=url)
            self.assertIn(("openai_base_url",), [item["loc"] for item in error.exception.errors()])

    async def test_real_mode_without_prices_fails_startup(self):
        price = Decimal("1")
        for input_price, output_price in ((None, None), (price, None), (None, price)):
            with self.subTest(input_price=input_price, output_price=output_price):
                config = settings(
                    fake_llm=False,
                    input_usd_per_million_tokens=input_price,
                    output_usd_per_million_tokens=output_price,
                )
                application = create_app(config)
                # Mask only the key lookup, so a missing key cannot hide a missing price.
                with patch.object(Settings, "openai_api_key", create=True) as key, \
                     patch("app.clients.llm_client.AsyncOpenAI") as constructor:
                    key.get_secret_value.return_value = "not-a-credential"
                    config.__dict__["openai_api_key"] = key
                    constructor.return_value.close = AsyncMock()
                    with self.assertRaises(SecurityError) as error:
                        async with application.router.lifespan_context(application):
                            self.fail("Real mode started without both prices")
                    self.assertEqual(error.exception.code, "MODEL_PRICE_NOT_CONFIGURED")
                    constructor.return_value.responses.create.assert_not_called()

    async def test_real_mode_without_key_preserves_startup_error(self):
        config = settings(fake_llm=False, input_usd_per_million_tokens=Decimal("1"),
                          output_usd_per_million_tokens=Decimal("2"))
        application = create_app(config)
        with patch("app.clients.llm_client.AsyncOpenAI") as constructor:
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                async with application.router.lifespan_context(application):
                    self.fail("Real mode started without a key")
            constructor.assert_not_called()

    async def test_provider_client_receives_base_url_without_request(self):
        config = settings(fake_llm=False, openai_base_url=BASE_URL, openai_timeout_seconds=15,
                          input_usd_per_million_tokens=Decimal("1"),
                          output_usd_per_million_tokens=Decimal("2"))
        key = Mock()
        key.get_secret_value.return_value = "not-a-credential"
        config.openai_api_key = key
        with patch("app.clients.llm_client.AsyncOpenAI") as constructor:
            provider = constructor.return_value
            provider.close = AsyncMock()
            client = OpenAiLlmClient(config)
            constructor.assert_called_once_with(api_key="not-a-credential", timeout=15,
                                                max_retries=0, base_url=BASE_URL)
            await client.close()
            provider.close.assert_awaited_once_with()
            provider.responses.create.assert_not_called()
