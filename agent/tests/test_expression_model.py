import numpy as np

from expression_model import happiness, prepare


def test_the_crop_becomes_the_models_input():
    out = prepare(np.zeros((90, 60, 3), dtype=np.uint8))
    assert out.shape == (1, 3, 224, 224) and out.dtype == np.float32
    blue_only = np.zeros((10, 10, 3), dtype=np.uint8)
    blue_only[:, :, 0] = 255                       # BGR in, RGB out
    assert prepare(blue_only)[0, 2].mean() > 2.0 > 0 > prepare(blue_only)[0, 0].mean()


def test_happiness_is_the_fifth_of_eight_scores():
    assert happiness([0, 0, 0, 0, 5, 0, 0, 0]) > 0.9
    assert happiness([5, 0, 0, 0, 0, 0, 0, 0]) < 0.1
