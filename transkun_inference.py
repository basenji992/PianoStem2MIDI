"""Run the pinned Transkun CLI with inference-only compatibility fixes."""

import os
import pickle
from pathlib import Path
from unittest.mock import patch

import torch
import torch.utils.checkpoint


def checkpoint_for_inference(original):
    def checkpoint(function, *args, **kwargs):
        # Transkun 2.0.1 calls checkpoint(layer, tensor) even in no-grad mode.
        # No backward pass means there is nothing to recompute.
        if not torch.is_grad_enabled() and not kwargs:
            return function(*args)
        kwargs.setdefault("use_reentrant", False)
        return original(function, *args, **kwargs)
    return checkpoint


def load_for_inference(original, bundled_weight):
    def load(path, *args, **kwargs):
        if "weights_only" in kwargs:
            return original(path, *args, **kwargs)
        try:
            return original(path, *args, weights_only=True, **kwargs)
        except pickle.UnpicklingError:
            # Some official checkpoints contain training metadata. Only trust
            # the model shipped by the pinned Transkun package, never custom
            # checkpoint paths. Do not retry other I/O or runtime errors.
            if (not isinstance(path, (str, os.PathLike))
                    or Path(path).resolve() != bundled_weight):
                raise
            return original(path, *args, weights_only=False, **kwargs)
    return load


def main():
    from transkun import transcribe

    bundled_weight = (Path(transcribe.__file__).parent / "pretrained" / "2.0.pt").resolve()
    with patch.object(torch, "load", new=load_for_inference(torch.load, bundled_weight)), \
         patch.object(torch.utils.checkpoint, "checkpoint",
                      new=checkpoint_for_inference(torch.utils.checkpoint.checkpoint)):
        transcribe.main()


if __name__ == "__main__":
    main()
