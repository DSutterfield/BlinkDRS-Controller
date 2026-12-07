"""Reject contradictory raw animal handoffs; motion linking handles fragments."""
import os


def compatible(track, detection, vector, model, quality):
    if os.environ.get('BLINK_ANIMAL_REVIEW_ROUTES')!='1':
        return True
    if track.get('subject_type') not in ('Cat','Dog') or detection['subject_type'] not in ('Cat','Dog'):
        return True
    previous=track.get('embedding'); prior_model=track.get('embedding_model')
    if (not previous or not vector or model!=prior_model or not (model or '').startswith('dinov2-small-cls-v1:')
            or min(quality,track.get('quality_score',0))<.2 or len(previous)!=len(vector)):
        return True
    from animal_review_routes import cosine
    # Location overlap alone cannot turn a black animal into a light one.
    # Ordinary detections remain separate observations. Weak proposals still
    # obey the existing rule that they cannot create a new animal on their own.
    return cosine(previous,vector)>=.45


def unsupported_birth(frame_type, vector, model, quality, models):
    """A contradicted handoff is not permission to invent a background animal."""
    if frame_type!='Unknown' or vector is None or quality<.2:
        return False
    from subject_type_check import rank_types
    from route_species import presence_result
    ranks=rank_types(getattr(models,'type_references',[]),vector,model)
    return presence_result(ranks,quality).get('person_veto',False)
