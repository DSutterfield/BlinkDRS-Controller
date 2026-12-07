"""Float64 unit-ridge coefficients; solve the smaller equivalent system.

Training data, source weights, centering and decision thresholds stay with
the caller. The identity regularizer keeps both formulations nonsingular.
"""
import numpy as np

def coefficients(a,b):
 if a.ndim!=2 or b.ndim!=2 or a.shape[0]!=b.shape[0]:raise ValueError('Ridge matrix dimensions disagree')
 if a.dtype!=np.float64 or b.dtype!=np.float64:raise ValueError('Ridge solver requires float64 inputs')
 if not np.isfinite(a).all()or not np.isfinite(b).all():raise ValueError('Ridge inputs must be finite')
 rows,features=a.shape
 if rows>features:return np.linalg.solve(a.T@a+np.eye(features),a.T@b)
 return a.T@np.linalg.solve(a@a.T+np.eye(rows),b)
