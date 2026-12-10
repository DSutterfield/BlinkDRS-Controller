"""Dell worker budget policy1.0.0,2026-12-10. Pi RPCs always use one thread."""
VERSION='1.0.0'
UPDATED='2026-12-10'

def dell_proposal_threads(config):
    value=config.get('proposal_ai_threads',1)
    if type(value)is not int or value not in(1,2):
        raise ValueError('Dell proposal threads must be integer1or2')
    if value==2 and config.get('cat_proposal_backend')!='ort':
        raise ValueError('Two Dell proposal threads require the qualified ORT backend')
    return value

def check_worker_budgets(config):
    if type(config.get('max_slots'))is not int or config['max_slots']!=3:
        raise ValueError('Dell requires three workers')
    if type(config.get('route_ai_threads'))is not int or config['route_ai_threads']!=1:
        raise ValueError('Torch inference must remain at one thread')
    return dict(torch=1,opencv=1,proposal=dell_proposal_threads(config),pi_proposal=1)
