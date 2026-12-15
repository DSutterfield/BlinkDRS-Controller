"""Private five-arm budget plan; no production mutation."""
ARMS={'baseline-before':(1,2),'torch2-control':(2,2),'pinned-control':(2,2),'candidate':(2,2),'baseline-after':(1,2)}
def configure(mode,environ):
 if mode not in ARMS:raise ValueError('Unknown private experiment arm')
 torch,proposal=ARMS[mode]
 # Verify the inherited production wait behavior before setting only thread budgets.
 if environ.get('OMP_WAIT_POLICY')!='PASSIVE' or environ.get('KMP_BLOCKTIME')!='0':raise ValueError('Frozen production environment is not passive/0')
 environ.update(BLINK_AI_THREADS=str(torch),BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS=str(proposal))
 return torch,proposal

def faster_than_controls(totals):
 if set(totals)!=set(ARMS):raise ValueError('All five arms required')
 if not all(type(v)in(int,float)and 0<v<float('inf')for v in totals.values()):raise ValueError('Finite positive timings required')
 return totals['candidate']<min(v for k,v in totals.items()if k!='candidate')
