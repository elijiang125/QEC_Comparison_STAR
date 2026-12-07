"""Tesseract as a sinter decoder, for the bicycle-chain memory sweeps.

It makes the same Tesseract calls as the validated runs in
`hardware/experiments.py` (`predictor`): a `TesseractConfig` built from the
undecomposed detector error model, then one `decode` per shot, which returns
the predicted observable flips. The settings come from the caller (simulate.py
passes `DECODERS["tesseract"]`, the ones in docs/udaya/VALIDATION.md).

`tesseract-decoder` is optional and has no Windows build. Install it on macOS
or Linux with `pip install -e '.[tesseract]'`. It is imported only when a
decoder is compiled, so this module loads without it.
"""
import numpy as np
import sinter


def require_tesseract():
    """The `tesseract` module of tesseract-decoder, or a clear ImportError."""
    try:
        from tesseract_decoder import tesseract
    except ImportError as e:
        raise ImportError("the Tesseract decoder needs `pip install tesseract-decoder` "
                          "(there is no Windows build; run it on macOS or Linux)") from e
    return tesseract


class TesseractDecoder(sinter.Decoder):
    """sinter custom decoder. Defined at module level so worker processes can unpickle it."""

    def __init__(self, **settings):
        self.settings = settings

    def compile_decoder_for_dem(self, *, dem):
        tesseract = require_tesseract()
        search = tesseract.TesseractDecoder(tesseract.TesseractConfig(dem, **self.settings))
        return CompiledTesseract(search, dem.num_detectors, dem.num_observables)


class CompiledTesseract(sinter.CompiledDecoder):
    def __init__(self, search, num_detectors: int, num_observables: int):
        self.search = search
        self.num_detectors = num_detectors
        self.num_observables = num_observables

    def decode_shots_bit_packed(self, *, bit_packed_detection_event_data):
        dets = np.unpackbits(bit_packed_detection_event_data, axis=1, count=self.num_detectors,
                             bitorder="little").astype(bool)
        predictions = np.zeros((dets.shape[0], self.num_observables), dtype=np.uint8)
        for i, shot in enumerate(dets):
            predictions[i] = np.asarray(self.search.decode(shot), dtype=np.uint8)[:self.num_observables]
        return np.packbits(predictions, axis=1, bitorder="little")
