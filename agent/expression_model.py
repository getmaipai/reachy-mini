"""HUM-72: the on-robot expression model (EmotiEffLib enet_b0_8, Apache-2.0). It only answers "is this face smiling?".

The crop is dropped when the call returns; nothing is stored or sent.
"""
import numpy as np

SIZE = 224
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
HAPPY = 4                    # anger, contempt, disgust, fear, happiness, neutral, sadness, surprise
SMILE_AT = 0.6


def prepare(crop):
    """A BGR picture of a face as the model's 1x3x224x224 input."""
    height, width = crop.shape[:2]
    rows = (np.arange(SIZE) * height // SIZE).clip(0, height - 1)
    cols = (np.arange(SIZE) * width // SIZE).clip(0, width - 1)
    rgb = crop[rows][:, cols][:, :, ::-1].astype(np.float32) / 255.0
    return ((rgb - MEAN) / STD).transpose(2, 0, 1)[None].astype(np.float32)


def happiness(logits):
    z = np.asarray(logits, dtype=np.float64).ravel()
    p = np.exp(z - z.max())
    return float(p[HAPPY] / p.sum())


def load(path):
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = ort.InferenceSession(path, options, providers=["CPUExecutionProvider"])
    name = session.get_inputs()[0].name

    def smiling(crop):
        if crop.size == 0:
            return False
        return happiness(session.run(None, {name: prepare(crop)})[0]) >= SMILE_AT
    return smiling
