"""Use Google's frozen TFLite YAMNet scores as context for a trained comparator."""

from hashlib import sha256
from pathlib import Path

from ai_edge_litert.interpreter import Interpreter
import numpy as np

from .detection import SAMPLE_RATE

WEIGHTS = Path(__file__).resolve().parent / "weights" / "yamnet.tflite"
SOURCE = "https://storage.googleapis.com/mediapipe-models/audio_classifier/yamnet/float32/1/yamnet.tflite"
SHA256 = "4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf"


class Yamnet:
    def __init__(self, weights: Path = WEIGHTS) -> None:
        with weights.open("rb") as handle:
            digest = sha256(handle.read()).hexdigest()
        if digest != SHA256:
            raise ValueError(f"Unexpected SHA-256 for YAMNet weights at {weights}.")
        self.interpreter = Interpreter(model_path=str(weights), num_threads=2)
        self.interpreter.allocate_tensors()
        in_tensor = self.interpreter.get_input_details()[0]
        self.samples, = in_tensor["shape"]
        self.input = in_tensor["index"]
        output = self.interpreter.get_output_details()[0]
        self.classes = output["shape"][-1]
        self.output = output["index"]

    def context(self, audio: np.ndarray, times: np.ndarray) -> np.ndarray:
        left = self.samples // 2
        padded = np.pad(audio, (left, self.samples - left))
        result = np.empty((len(times), self.classes), dtype=np.float32)
        for i, instant in enumerate(times):
            start = round(instant * SAMPLE_RATE)
            window = padded[start:start + self.samples]
            self.interpreter.set_tensor(self.input, window.astype(np.float32, copy=False))
            self.interpreter.invoke()
            result[i] = self.interpreter.get_tensor(self.output)[0]
        return np.log1p(result * 100)
