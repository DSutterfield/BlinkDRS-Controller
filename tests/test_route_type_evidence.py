import unittest
from route_type_evidence import corroborate
from cat_proposals import MODEL_SHA256


def candidate(key='source',at=0,box=None):
    return dict(key=key,crop_seconds=at,review_crop_box=box or [0,0,100,100],crop_jpeg=key.encode())


def detection(kind='Cat',family='ssd',frame=0,confidence=.8,box=None):
    row=dict(frame=frame,box=box or [0,0,100,100],confidence=confidence,subject_type=kind)
    if family=='ssd':row['proposal_source']='native-ssd'
    else:row['detector_model']='yolo11s-cat-onnx-v1:'+MODEL_SHA256
    return row


def evidence(top='Dog',chosen_score=.38):
    scores={'Dog':.66,'Cat':chosen_score,'Person':-.04}
    if top=='Cat':scores.update(Cat=.48,Dog=.36,Person=.15)
    return dict(quality_score=1.,person_veto=False,type_ranks=sorted([
        dict(subject_type=k,score=v,independent_similarities=[.65,.61])for k,v in scores.items()
    ],key=lambda r:-r['score']))


class TypeCorroborationTests(unittest.TestCase):
    def test_clear_unresolved_body_wins_before_later_misleading_species_view(self):
        from route_species import resolve
        body=dict(candidate('0:Dog:[0,0,200,200]',box=[0,0,200,200]),subject_type='Unknown',views=[])
        later=dict(candidate('30:Cat:[0,0,150,150]',1,[0,0,150,150]),subject_type='Cat',views=[])
        answer=evidence();answer['type_ranks']=[dict(subject_type=k,score=s,independent_similarities=[.6,.55])for k,s in [('Dog',.46),('Cat',.448),('Person',.09)]]
        strong=evidence('Cat');strong['type_ranks'][0]['score']=.9
        data=dict(fps=30,proposals=[detection('Dog',box=[0,0,200,200]),detection('Dog','yolo',box=[0,0,200,200])])
        self.assertEqual(resolve([body,later],lambda jpeg:answer if jpeg==body['crop_jpeg']else strong,data)[0],'Dog')

    def test_independent_detector_heads_can_resolve_conflicting_crop_rank(self):
        data=dict(fps=30,proposals=[detection(),detection(family='yolo')])
        kind,audit=corroborate([candidate()],lambda jpeg:evidence(),data)
        self.assertEqual(kind,'Cat');self.assertEqual(audit['method'],'independent_detector_type_support')

    def test_repeated_frames_need_matching_learned_type_support(self):
        rows=[candidate('a'),candidate('b',1)]
        data=dict(fps=30,proposals=[detection(),detection(frame=30)])
        self.assertEqual(corroborate(rows,lambda jpeg:evidence('Cat'),data)[0],'Cat')
        self.assertIsNone(corroborate(rows,lambda jpeg:evidence(),data))

    def test_duplicate_tiles_are_not_independent_frames_or_models(self):
        data=dict(fps=30,proposals=[detection(),detection(confidence=.99)])
        self.assertIsNone(corroborate([candidate()],lambda jpeg:evidence('Cat'),data))

    def test_conflicting_strong_species_stays_unknown(self):
        data=dict(fps=30,proposals=[detection(),detection('Dog','yolo')])
        self.assertIsNone(corroborate([candidate()],lambda jpeg:evidence(),data))

    def test_a_neighboring_animal_cannot_supply_type_evidence(self):
        data=dict(fps=30,proposals=[detection(),detection(family='yolo',box=[200,0,300,100])])
        self.assertIsNone(corroborate([candidate()],lambda jpeg:evidence(),data))

    def test_a_large_merged_box_does_not_validate_a_small_crop(self):
        data=dict(fps=30,proposals=[detection(box=[0,0,1000,1000]),detection(family='yolo')])
        self.assertIsNone(corroborate([candidate()],lambda jpeg:evidence(),data))

    def test_person_veto_low_quality_and_missing_independent_references_abstain(self):
        data=dict(fps=30,proposals=[detection(),detection(family='yolo')])
        for change in (dict(person_veto=True),dict(quality_score=.1),dict(type_ranks=[])):
            answer=evidence();answer.update(change)
            self.assertIsNone(corroborate([candidate()],lambda jpeg:answer,data))
        answer=evidence()
        next(r for r in answer['type_ranks']if r['subject_type']=='Cat')['independent_similarities']=[.99]
        self.assertIsNone(corroborate([candidate()],lambda jpeg:answer,data))

    def test_tiny_part_and_low_detector_confidence_cannot_resolve_type(self):
        data=dict(fps=30,proposals=[detection(),detection(family='yolo')])
        self.assertIsNone(corroborate([candidate(box=[0,0,20,20])],lambda jpeg:evidence(),data))
        data['proposals'][1]['confidence']=.59
        self.assertIsNone(corroborate([candidate()],lambda jpeg:evidence(),data))

    def test_unknown_detector_model_cannot_claim_independence(self):
        other=detection(family='yolo');other['detector_model']='unverified-model'
        data=dict(fps=30,proposals=[detection(),other])
        self.assertIsNone(corroborate([candidate()],lambda jpeg:evidence(),data))

    def test_names_do_not_affect_type_and_missing_evidence_never_creates_it(self):
        row=candidate();row.update(identity_id=123,suggested_name='Duke',suggestion_tier='probable')
        self.assertIsNone(corroborate([row],lambda jpeg:evidence(),None))
        data=dict(fps=30,proposals=[detection(),detection(family='yolo')])
        self.assertEqual(corroborate([row],lambda jpeg:evidence(),data)[0],'Cat')


if __name__=='__main__':unittest.main()
