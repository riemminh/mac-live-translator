import queue

from mac_live_translator.pipeline.queueing import put_making_room


def test_full_queue_drops_oldest_and_keeps_new():
    q: queue.Queue = queue.Queue(maxsize=2)
    q.put("a"), q.put("b")
    assert put_making_room(q, "stopped") and list(q.queue) == ["b", "stopped"]


def test_consumer_draining_in_between_does_not_raise():
    class Racy(queue.Queue):
        def put_nowait(self, item):
            if not self.calls:
                self.calls += 1
                raise queue.Full  # looked full, but get_nowait finds it empty
            return super().put_nowait(item)

    q = Racy(maxsize=1)
    q.calls = 0
    assert put_making_room(q, "stopped") and list(q.queue) == ["stopped"]


def test_gives_up_without_raising_when_it_never_fits():
    class Never(queue.Queue):
        def put_nowait(self, item):
            raise queue.Full

    assert put_making_room(Never(), "x") is False
