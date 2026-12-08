"""Bound route matching and exact source-picture loading separately 1.0.0, 2026-12-08."""
import math,time

class AssociationBudget:
    def __init__(self,seconds,cancel,*,source_seconds=0):
        for value,minimum,maximum in ((seconds,1,240),(source_seconds,0,120)):
            if type(value)not in(int,float)or not math.isfinite(value)or not minimum<=value<=maximum:
                raise ValueError('Invalid route stage budget')
        self.seconds=seconds;self.source_seconds=source_seconds;self.cancel=cancel
        self.started=None;self.source_spent=0.;self.source_started=None
    def restart(self):
        if self.source_started is not None:raise RuntimeError('Source load still active')
        self.started=time.monotonic();self.source_spent=0.
    def elapsed(self):
        now=time.monotonic();loading=0. if self.source_started is None else now-self.source_started
        return dict(association_seconds=now-self.started-self.source_spent-loading,
                    source_seconds=self.source_spent+loading)
    def __call__(self):
        self.cancel();elapsed=self.elapsed()
        if self.source_seconds and elapsed['source_seconds']>self.source_seconds:
            raise TimeoutError('Offline route source-picture loading budget reached')
        if elapsed['association_seconds']>self.seconds:
            raise TimeoutError('Offline route-association budget reached')
    def source_load(self,read):
        if not self.source_seconds:return read()
        self()
        if self.source_started is not None:raise RuntimeError('Nested source loading is not supported')
        self.source_started=time.monotonic()
        try:result=read()
        finally:
            self.source_spent+=time.monotonic()-self.source_started;self.source_started=None
        self();return result
