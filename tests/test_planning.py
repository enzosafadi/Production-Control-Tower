import unittest
import tempfile
from pathlib import Path
from planning import demo_data,schedule,summarize,oee,center_load
from review_store import save_scenario,decide,records

class PlanningTests(unittest.TestCase):
    def setUp(self): self.orders,self.centers=demo_data()
    def test_no_overlap_and_dependencies(self):
        result=schedule(self.orders,self.centers,outage_center='CNC-01',outage_start=8,outage_hours=6)
        for center,group in result.groupby('center'):
            prev=0
            for row in group.sort_values('start').itertuples():
                self.assertGreaterEqual(row.start,prev)
                self.assertGreaterEqual(row.start,row.release)
                self.assertEqual(self.centers.set_index('center').loc[center,'skill'],row.skill)
                if center=='CNC-01': self.assertTrue(row.end<=8 or row.start>=14)
                if row.predecessor: self.assertGreaterEqual(row.start,result.set_index('order').loc[row.predecessor,'end'])
                prev=row.end
    def test_dispatch_rules_and_horizon(self):
        for rule in ['Due date','Priority','Shortest processing']:
            result=schedule(self.orders,self.centers,rule=rule)
            self.assertEqual(len(result),36)
            self.assertEqual(summarize(result)['beyond_horizon'],int((result.end>40).sum()))
    def test_cycle_and_missing_skill(self):
        self.orders.loc[0,'predecessor']='WO-001-Q'
        with self.assertRaises(ValueError): schedule(self.orders,self.centers)
        self.orders.loc[0,'predecessor']=''
        self.orders.loc[0,'skill']='Unknown'
        with self.assertRaises(ValueError): schedule(self.orders,self.centers)
    def test_capacity_outage_overlap(self):
        result=schedule(self.orders,self.centers)
        load=center_load(result,self.centers,outage_center='CNC-01',outage_start=38,outage_hours=8)
        self.assertEqual(load.set_index('center').loc['CNC-01','available_hours'],38)
    def test_oee_validation(self):
        self.assertAlmostEqual(oee(480,45,1,380,365)['oee'],365/480)
        with self.assertRaises(ValueError): oee(480,45,2,380,365)
    def test_review_transition_and_durable_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'review.db'
            sid=save_scenario('Outage',{'input':8},'Planner','Review impact',path)
            decide(sid,'Accepted for planning','Reviewer','Checked constraints',path)
            saved,events=records(path)
            self.assertEqual(saved[0][2],'Accepted for planning')
            self.assertEqual(len(events),2)
            with self.assertRaises(ValueError): decide(sid,'Rejected','Other','Late change',path)
