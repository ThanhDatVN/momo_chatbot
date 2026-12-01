"""Disposable test-only clock control. Never copied into the production app/image."""
from fastapi import Header, HTTPException
from app.main import create_app
from app.request_limits import RequestLimits

clock = [100.0]
app = create_app(provider=None, request_limits=RequestLimits(
    max_body_bytes=2048, creations_per_minute=1, mutations_per_minute=1), quota_clock=lambda: clock[0])


@app.post('/test/advance')
def advance(x_test_control: str | None = Header(default=None)):
    if x_test_control != 'disposable_r4_clock_control':
        raise HTTPException(404)
    clock[0] += 60
    return {'advanced': True}
