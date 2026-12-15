"""Coverage reporting distinguishes negative controls from protected-only rows."""
def decision_coverage(rows):
 if len(rows)!=2 or {row['mode']for row in rows}!={'baseline-before','candidate'}:raise ValueError('Both qualification arms required')
 positive=all(row['prepared_count']>0 for row in rows)
 negative=all(row['raw_observations']==0 and row['replayed']==0 and row['prepared_count']==0 for row in rows)
 return dict(unprotected_scoring_coverage=positive,negative_scene_coverage=negative,decision_coverage_complete=positive or negative)
