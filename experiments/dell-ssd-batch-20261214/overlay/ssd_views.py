"""Bounded same-frame SSD views; keep their order and pause between pairs."""
from itertools import islice
from PIL import Image

def prepare_image(models,view):
    return models.detector_transform(Image.fromarray(models.cv2.cvtColor(view,models.cv2.COLOR_BGR2RGB)))


def contiguous_inputs(models, images):
    """Copy CPU float inputs into planar buffers; preserve every pixel value."""
    if getattr(models, 'ssd_contiguous_inputs', False) is not True:
        return images
    stats = getattr(models, 'ssd_input_stats', None)
    if not isinstance(stats, dict):
        stats = models.ssd_input_stats = dict(copied=0, already_contiguous=0, unsupported=0)
    result = []
    for image in images:
        if (getattr(image, 'dtype', None) == models.torch.float32
                and image.device.type == 'cpu' and not image.requires_grad):
            if image.is_contiguous():
                stats['already_contiguous'] += 1
            else:
                image = image.contiguous()
                stats['copied'] += 1
        else:
            stats['unsupported'] += 1
        result.append(image)
    return result


def iter_ssd_views(models, views, checkpoint=None):
    size = getattr(models, 'ssd_batch_size', 1)
    if type(size) is not int or size not in (1, 2, 4):
        raise ValueError('Private SSD batch size must be1,2or4')
    views = iter(views)
    while True:
        batch = list(islice(views, size))
        if not batch:
            return
        if checkpoint:
            checkpoint()
        images = [prepare_image(models,view)for view,_,_ in batch]
        images = contiguous_inputs(models, images)
        with models.torch.inference_mode():
            from ssd_preprocess import owned_inputs
            with owned_inputs(models.detector,images):
                results = models.detector(images)
        if len(results) != len(batch):
            raise RuntimeError('SSD returned an unexpected number of views')
        for (view, x, y), result in zip(batch, results):
            yield view, x, y, result
