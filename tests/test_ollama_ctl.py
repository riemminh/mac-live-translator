from benchmarks.ollama_ctl import unload_and_verify


class FakeResp:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


class FakeHttp:
    """Model stays loaded for `stay` /api/ps polls after unload (None = forever)."""

    def __init__(self, stay=0, post_error=None, ps_error=None):
        self.stay, self.post_error, self.ps_error = stay, post_error, ps_error
        self.posts, self.polls = [], 0

    def post(self, url, json, timeout):
        if self.post_error:
            raise self.post_error
        self.posts.append((url, json))

    def get(self, url, timeout):
        if self.ps_error:
            raise self.ps_error
        self.polls += 1
        loaded = self.stay is None or self.polls <= self.stay
        return FakeResp({"models": [{"name": "m", "model": "m"}] if loaded else []})


class Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


def run(http, timeout_s=5.0):
    c = Clock()
    return unload_and_verify("m", http=http, timeout_s=timeout_s, poll_s=1.0, clock=c.now, sleep=c.sleep)


def test_unload_ok_immediately():
    http = FakeHttp(stay=0)
    assert run(http) == (True, "unloaded")
    assert http.posts[0][1] == {"model": "m", "keep_alive": 0}


def test_unload_ok_after_polling():
    http = FakeHttp(stay=2)
    assert run(http)[0] is True and http.polls == 3


def test_unload_timeout_is_failure():
    ok, reason = run(FakeHttp(stay=None), timeout_s=3.0)
    assert ok is False and "still loaded" in reason


def test_unload_request_error():
    ok, reason = run(FakeHttp(post_error=OSError("boom")))
    assert ok is False and "unload request failed" in reason


def test_ps_error_is_failure():
    ok, reason = run(FakeHttp(ps_error=OSError("down")))
    assert ok is False and "/api/ps failed" in reason
