import json

from aggregate_latency import aggregate, percentile, to_markdown


def test_percentile_interpolates():
    assert percentile([1, 2, 3, 4], 0.5) == 2.5
    assert percentile([5], 0.95) == 5


def test_missing_devices_are_marked_pending(tmp_path):
    (tmp_path / "devices").mkdir()
    sample = {"preprocessMs": 1, "encoderMs": 10, "decoderMs": 2, "vectorizeMs": 3, "totalMs": 6}
    device = {
        "device_class": "laptop",
        "device_label": "test laptop",
        "user_agent": "ua",
        "hardware_concurrency": 8,
        "execution_provider": "wasm",
        "model_download_ms": 100,
        "session_creation_ms": 50,
        "peak_js_heap_bytes": None,
        "samples": [sample, sample],
    }
    (tmp_path / "devices" / "laptop.json").write_text(json.dumps(device))
    data = aggregate(tmp_path)
    assert data["pending"] == ["android", "iphone14"]
    table = to_markdown(data)
    assert "test laptop" in table and "pending device run" in table
