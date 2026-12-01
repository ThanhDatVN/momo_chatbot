"""Only the disposable DOM runner enables this test-double application."""
from app.main import create_app
from ai_fixtures import LocalAIFake
app=create_app(provider=None,local_ai_backend=LocalAIFake())
