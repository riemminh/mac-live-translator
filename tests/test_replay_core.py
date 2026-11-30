import queue
import wave

import numpy as np
import pytest

from benchmarks.replay_core import EventLog, feed, read_wav, schedule, to_blocks


def write_wav(path, samples, rate=16000, channels=1):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.asarray(samples, dtype="<i2").tobytes())


def test_read_wav_scales_and_rejects_stereo(tmp_path):
    p = tmp_path / "a.wav"
    write_wav(p, [0, 16384, -32768])
    pcm, rate = read_wav(p)
    assert rate == 16000 and pcm.tolist() == [0.0, 0.5, -1.0]
    s = tmp_path / "s.wav"
    write_wav(s, [0, 0], channels=2)
    with pytest.raises(ValueError):
        read_wav(s)


def test_to_blocks_20ms_stereo_and_padding():
    blocks = to_blocks(np.ones(320 * 2 + 10, dtype=np.float32), 16000)
    assert len(blocks) == 3
    assert all(b.shape == (320, 2) and b.dtype == np.float32 for b in blocks)
    assert blocks[2][10:].sum() == 0  # zero padded tail
    assert len(to_blocks(np.ones(640, dtype=np.float32), 16000)) == 2


def test_schedule_offsets():
    assert schedule(4) == pytest.approx([0.0, 0.02, 0.04, 0.06])


class Clock:
    def __init__(self):
        self.t = 100.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def test_feed_real_time_schedule_and_seq():
    c = Clock()
    q = queue.Queue()
    blocks = to_blocks(np.zeros(320 * 3, dtype=np.float32), 16000)
    dropped = feed(blocks, q, EventLog(c.now), c.now, c.sleep)
    items = [q.get_nowait() for _ in range(3)]
    assert dropped == 0 and [i[0] for i in items] == [1, 2, 3]
    assert [i[1] for i in items] == pytest.approx([100.0, 100.02, 100.04])
    assert sum(c.sleeps) == pytest.approx(0.04)


def test_feed_logs_drop_on_full_queue():
    c = Clock()
    log = EventLog(c.now)
    q = queue.Queue(maxsize=1)
    dropped = feed(to_blocks(np.zeros(320 * 3, dtype=np.float32), 16000), q, log, c.now, c.sleep)
    assert dropped == 2
    assert [r["event"] for r in log.rows] == ["audio_dropped"] * 2


def test_event_log_write_relative_time_no_overwrite(tmp_path):
    c = Clock()
    log = EventLog(c.now)
    c.t += 1.5
    log.emit("english_final", {"id": 1, "text": "hi"})
    f = tmp_path / "e.jsonl"
    log.write(f)
    assert '"t": 1.5' in f.read_text() and '"english_final"' in f.read_text()
    with pytest.raises(FileExistsError):
        log.write(f)
