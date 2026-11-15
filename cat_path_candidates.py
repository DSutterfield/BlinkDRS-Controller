"""Eligible native unresolved animal fragments; never human-confirmed labels."""
def unresolved_cat_fragment(track):
    """Only a native Cat proposal with an unresolved final Type is eligible.

    This is not a confirmed Unknown Cat and does not itself establish presence.
    Matched fresh Cat boxes and a natively classified Cat group member
    must still support the motion link before its Type can be recovered.
    """
    import ast
    if track.get('subject_type')!='Unknown' or track.get('confirmed') or track.get('analysis_excluded'):return False
    try:
        frame,kind,box=track['key'].split(':',2)
        return frame.isdigit() and kind=='Cat' and ast.literal_eval(box)==track.get('first_box')
    except (ValueError,SyntaxError,KeyError):return False

