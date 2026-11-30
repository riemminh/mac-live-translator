import pytest

from benchmarks.common import MIN_N_P95, loaded_model_mem_mb, min_n, out_path, percentile, write_jsonl


def test_percentile_none_for_empty_and_small():
    assert percentile([], 50) is None
    assert percentile([1.0, 2.0], 50) is None  # n < 3
    assert percentile([float(i) for i in range(MIN_N_P95 - 1)], 95) is None


def test_percentile_values():
    assert percentile([1.0, 2.0, 3.0], 50) == 2.0
    data = [float(i) for i in range(1, 21)]  # n == 20
    assert percentile(data, 95) == pytest.approx(19.05)
    assert percentile(data, 50) == pytest.approx(10.5)


def test_min_n():
    assert min_n(95) == 20 and min_n(99) == 20 and min_n(50) == 3


def test_loaded_model_mem_mb_uses_injected_models():
    r = loaded_model_mem_mb([{"size": 2**20 * 100, "size_vram": 2**20 * 40}])
    assert r == {"loaded_model_mem_mb": 100.0, "loaded_model_vram_mb": 40.0}
    assert "ollama_rss_mb" not in r
    assert loaded_model_mem_mb([])["loaded_model_mem_mb"] == 0.0


def test_out_path_unique_and_no_overwrite(tmp_path):
    assert out_path("t", "aaaa") != out_path("t", "bbbb")
    f = tmp_path / "x.jsonl"
    write_jsonl(f, [{"a": 1}])
    with pytest.raises(FileExistsError):
        write_jsonl(f, [{"a": 2}])
    assert f.read_text().strip() == '{"a": 1}'
