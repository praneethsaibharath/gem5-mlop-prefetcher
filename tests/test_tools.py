import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('collect',Path(__file__).resolve().parents[1]/'scripts/collect.py')
module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)

class ParserTests(unittest.TestCase):
    def make_run(self,root,label,cycles=100,complete=True,missing=False):
        run=root/'bench'/label; (run/'m5out').mkdir(parents=True)
        (run/'invocation.json').write_text(json.dumps(dict(workload='bench',label=label,
            workload_sha256='same',returncode=0)))
        (run/'m5out/run_metadata.json').write_text(json.dumps(dict(complete=complete,
            measured_instructions=200,options=dict(roi=200,warmup=100,train='miss'))))
        lines=['---------- Begin Simulation Statistics ----------',
               f'system.cpu.numCycles {cycles}',
               'system.cpu.dcache.prefetcher.pfIssued 5',
               'system.cpu.dcache.prefetcher.pfUseful 3']
        if not missing: lines.append('system.cpu.dcache.demandMisses::total 10')
        lines.append('---------- End Simulation Statistics ----------')
        # Earlier dump must not contaminate ROI results.
        text='---------- Begin Simulation Statistics ----------\nsystem.cpu.numCycles 999\n---------- End Simulation Statistics ----------\n'
        (run/'m5out/stats.txt').write_text(text+'\n'.join(lines))
    def test_last_block_normalization(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_run(root,'none',200); self.make_run(root,'mlop',100)
            rows={r['variant']:r for r in module.collect(root)}
            self.assertEqual(rows['mlop']['speedup'],2)
            self.assertEqual(rows['mlop']['mpki'],50)
            self.assertEqual(rows['mlop']['useful_per_issued'],.6)
    def test_invalid_runs_excluded(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_run(root,'none',complete=False)
            self.make_run(root,'mlop',missing=True)
            rows=module.collect(root)
            self.assertTrue(all(not r['valid'] for r in rows))
            self.assertTrue(all('speedup' not in r for r in rows))
    def test_missing_baseline_no_speedup(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_run(root,'mlop')
            row=module.collect(root)[0]
            self.assertTrue(row['valid']); self.assertNotIn('speedup',row)

if __name__=='__main__': unittest.main()
