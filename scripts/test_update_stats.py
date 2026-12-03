import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from collections import Counter
import update_stats as u

D=dt.date.fromisoformat
NS={'s':'http://www.w3.org/2000/svg'}

class StatsTests(unittest.TestCase):
    def test_active_streak_today(self):
        counts={D('2026-12-01'):2,D('2026-12-02'):1,D('2026-12-03'):5}
        self.assertEqual(u.streaks(counts,D('2026-12-01'),D('2026-12-03'))[0],(3,D('2026-12-01'),D('2026-12-03')))
    def test_yesterday_and_reset(self):
        counts={D('2026-11-29'):1,D('2026-11-30'):3}
        self.assertEqual(u.streaks(counts,D('2026-11-29'),D('2026-12-01'))[0][0],2)
        self.assertEqual(u.streaks(counts,D('2026-11-29'),D('2026-12-02'))[0][0],0)
    def test_cross_year_and_longest(self):
        counts={D('2025-12-30'):1,D('2025-12-31'):3,D('2026-01-01'):1,D('2026-01-03'):2}
        current,longest=u.streaks(counts,D('2025-12-30'),D('2026-01-03'))
        self.assertEqual(current[0],1);self.assertEqual(longest,(3,D('2025-12-30'),D('2026-01-01')))
    def test_empty_and_leap_day(self):
        a,b=D('2024-02-28'),D('2024-03-01')
        self.assertEqual(u.streaks({},a,b)[1][0],0)
        self.assertEqual(u.streaks({d:1 for d in u.days_between(a,b)},a,b)[1][0],3)
    def test_year_api_and_dedup(self):
        def fake(query,v,token):
            if 'createdAt' in query:return {'user':{'createdAt':'2025-12-30T00:00:00Z'}}
            a,b=D(v['from'][:10]),D(v['to'][:10]); days=[{'date':d.isoformat(),'contributionCount':2} for d in u.days_between(a,b)]
            days.append({'date':'2025-12-30','contributionCount':2})
            return {'user':{'contributionsCollection':{'contributionCalendar':{'weeks':[{'contributionDays':days}]}}}}
        with patch.object(u,'api',side_effect=fake):
            start,counts=u.load_contributions('test',D('2026-01-03'),'dummy')
        self.assertEqual(start,D('2025-12-30'));self.assertEqual(sum(counts.values()),10)
    def test_incomplete_calendar_rejected(self):
        with patch.object(u,'api',side_effect=[{'user':{'createdAt':'2026-12-01T00:00:00Z'}},{'user':{'contributionsCollection':{'contributionCalendar':{'weeks':[]}}}}]):
            with self.assertRaisesRegex(RuntimeError,'Incomplete'):u.load_contributions('test',D('2026-12-03'),'dummy')
    def test_language_pagination(self):
        def page(name,size,more,cursor):return {'user':{'repositories':{'pageInfo':{'hasNextPage':more,'endCursor':cursor},'nodes':[{'languages':{'pageInfo':{'hasNextPage':False},'edges':[{'size':size,'node':{'name':name}}]}}]}}}
        with patch.object(u,'api',side_effect=[page('TypeScript',200,True,'cursor'),page('TypeScript',300,False,None)]) as mock:
            self.assertEqual(u.load_languages('test','dummy'),Counter({'TypeScript':500}))
            self.assertEqual(mock.call_args_list[1].args[1]['after'],'cursor')
    def test_svg_and_heatmap(self):
        a,b=D('2025-12-04'),D('2026-12-03');counts={d:i%9 for i,d in enumerate(u.days_between(a,b))}
        graph=ET.fromstring(u.activity(counts,b)); self.assertEqual(len(graph.findall('s:g',NS)),365)
        for svg in [u.summary(a,counts,b),u.languages(Counter({'TypeScript':100,'C#':30,'A&B':20})),u.languages({}),u.pending('Test')]:
            self.assertEqual(ET.fromstring(svg).tag,'{http://www.w3.org/2000/svg}svg')
    def test_validation_before_replacing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); (folder/'a.svg').write_text('old')
            with self.assertRaises(ET.ParseError):u.write_cards(folder,{'a.svg':u.pending('A'),'b.svg':'invalid'})
            self.assertEqual((folder/'a.svg').read_text(),'old')

if __name__=='__main__': unittest.main()
