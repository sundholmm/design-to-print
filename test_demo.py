import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dtp import demo
import workflow


class DemoTests(unittest.TestCase):
    def test_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'examples').symlink_to(workflow.ROOT / 'examples')
            (root / 'profile.example.json').write_text('{}')
            with patch.object(workflow, 'ROOT', root):
                for name in (*demo.NAMES, 'organizer'):
                    with self.subTest(name=name):
                        result = demo.run(root, name)
                        job = root / 'jobs' / result['job']
                        self.assertTrue(result['mesh_pass'])
                        self.assertFalse(result['print_ready'])
                        self.assertTrue((root / result['report']).is_file())
                        self.assertIn('missing or changed slice', workflow.check(job))
                        self.assertEqual(len(json.loads((job / 'mesh.json').read_text())),
                                         2 if name == 'coupon' else 1)
                self.assertEqual(len(list((root / 'jobs').iterdir())), len(demo.NAMES) + 1)
                with self.assertRaises(ValueError):
                    demo.run(root, '../elsewhere')
