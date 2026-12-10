import numpy as np

from common import decode_mask, encode_mask, size_bin
from metrics import bootstrap_ci, boundary_f, mask_iou, summarize
from prompts import distance_point, rough_loop


def square(size=100, low=20, high=80):
    mask = np.zeros((size, size), bool)
    mask[low:high, low:high] = True
    return mask


def test_iou_and_boundary_f_of_identical_masks():
    assert mask_iou(square(), square()) == 1
    assert boundary_f(square(), square()) == 1


def test_iou_of_disjoint_and_empty_masks():
    assert mask_iou(square(100, 0, 10), square(100, 50, 60)) == 0
    assert mask_iou(np.zeros((4, 4), bool), np.zeros((4, 4), bool)) == 1
    assert boundary_f(np.zeros((100, 100), bool), square()) == 0


def test_bootstrap_is_deterministic_and_brackets_the_mean():
    values = np.linspace(0, 1, 50)
    low, high = bootstrap_ci(values)
    assert bootstrap_ci(values) == [low, high]
    assert low < values.mean() < high


def test_summarize_rates():
    summary = summarize([0.4, 0.6, 0.8, 0.9], [0.5] * 4)
    assert summary["iou_ge_0_5"]["value"] == 0.75
    assert summary["iou_ge_0_75"]["value"] == 0.5


def test_size_bins():
    assert [size_bin(v) for v in (0.01, 0.05, 0.59)] == ["small", "medium", "large"]


def test_rle_round_trip():
    mask = square()
    assert np.array_equal(decode_mask(encode_mask(mask), 100, 100), mask)


def test_loop_is_seeded_and_surrounds_the_object():
    mask = square()
    a = rough_loop(mask, np.random.default_rng(1))
    assert np.array_equal(a, rough_loop(mask, np.random.default_rng(1)))
    assert a[:, 0].min() < 22 and a[:, 0].max() > 78


def test_distance_point_is_the_centre():
    assert distance_point(square()) == (49.5, 49.5) or distance_point(square()) == (50.5, 50.5)
