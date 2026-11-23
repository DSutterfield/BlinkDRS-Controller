"""Start Pi-local clip workers with the validated FP32 SSD memory layout."""
import logging

import identity_parallel
import identity_worker

_initialize = identity_parallel.initialize_models


def initialize_models(folder):
    _initialize(folder)
    models = identity_parallel._models
    models.detector.to(memory_format=models.torch.channels_last)
    logging.info('Pi-local SSD channels-last FP32 enabled')


if __name__ == '__main__':
    identity_parallel.initialize_models = initialize_models
    identity_worker.main()
