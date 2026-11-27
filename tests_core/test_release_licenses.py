"""Offline tests of the distribution notice collector, not a Windows installer test."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from tools.collect_release_licenses import collect, REVIEW_FLAGS, sha


class FakeDist:
    metadata = {'Name': 'Example', 'License-Expression': 'MIT'}
    version = '1.0'
    def __init__(self, root, files):
        self.root = root
        self.files = files
    def locate_file(self, path):
        return self.root / path


class LicenseCollectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / 'project'; self.project.mkdir()
        for name in ('LICENSE', 'COPYRIGHT.md', 'THIRD_PARTY_NOTICES.md'):
            (self.project / name).write_text(name, encoding='utf-8')
        (self.project / 'docs').mkdir()
        (self.project / 'docs/CHRONA_MODELS.md').write_text('models external', encoding='utf-8')
        (self.project / 'runtime').mkdir()
        (self.project / 'runtime/LICENSE').write_text('runtime original', encoding='utf-8')
        self.python = self.root / 'python'; self.python.mkdir()
        (self.python / 'LICENSE.txt').write_text('python original', encoding='utf-8')
        self.site = self.root / 'site'; self.site.mkdir()
        self.notice = self.site / 'Example-1.0.dist-info/licenses/LICENSE'
        self.notice.parent.mkdir(parents=True)
        self.notice.write_text('example original', encoding='utf-8')
        self.dist = FakeDist(self.site, [self.notice.relative_to(self.site), Path('../outside/LICENSE')])
        self.evidence = self.project / 'release-compliance'; self.evidence.mkdir()
        (self.evidence / 'SOURCE_LOCATIONS.md').write_text('Reviewed source locations fixture', encoding='utf-8')

    def bundle(self, name):
        bundle = self.root / name
        (bundle / '_internal/runtime').mkdir(parents=True)
        (bundle / 'TaskTimer.exe').write_bytes(b'fake app')
        (bundle / '_internal/runtime/llama-server.exe').write_bytes(b'fake server')
        (bundle / '_internal/runtime/ggml.dll').write_bytes(b'fake DLL')
        return bundle

    def collect(self, bundle):
        return collect(bundle, self.project, [self.dist], self.python)

    def approve(self, result):
        review = {'inventory_sha256': result['inventory_sha256'], 'reviewed_by': 'Fixture reviewer',
                  'source_url': 'https://github.com/mrTomny/TaskTimer/tree/' + 'a'*40,
                  **{key: True for key in REVIEW_FLAGS}}
        (self.evidence / 'review.json').write_text(json.dumps(review), encoding='utf-8')

    def test_original_notice_and_native_hashes(self):
        bundle = self.bundle('first'); result = self.collect(bundle)
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        expected = bundle / 'licenses/python-packages/Example-1.0/Example-1.0.dist-info/licenses/LICENSE'
        self.assertEqual(expected.read_bytes(), self.notice.read_bytes())
        self.assertEqual(result['inventory']['native_binaries'][0]['sha256'], sha(bundle/'_internal/runtime/ggml.dll'))
        self.assertTrue((bundle/'SOURCE_CODE.md').is_file())
        self.assertIn('PENDING', (bundle/'SOURCE_CODE.md').read_text())
        self.assertTrue((bundle/'licenses/CHRONA_MODELS.md').is_file())

    def test_matching_owner_review_and_changed_native_binary(self):
        result = self.collect(self.bundle('first')); self.approve(result)
        self.assertEqual(self.collect(self.bundle('second'))['status'], 'OWNER_REVIEW_RECORDED')
        third = self.bundle('third'); (third/'_internal/runtime/ggml.dll').write_bytes(b'changed')
        self.assertEqual(self.collect(third)['status'], 'REVIEW_REQUIRED')

    def test_changed_source_map_invalidates_review(self):
        self.approve(self.collect(self.bundle('first')))
        (self.evidence/'SOURCE_LOCATIONS.md').write_text('changed', encoding='utf-8')
        self.assertEqual(self.collect(self.bundle('second'))['status'], 'REVIEW_REQUIRED')

    def test_missing_license_and_runtime(self):
        self.dist.files = []
        bundle = self.bundle('first'); shutil.rmtree(bundle/'_internal/runtime')
        result = self.collect(bundle)
        self.assertTrue(any('No original notice' in issue for issue in result['issues']))
        self.assertTrue(any('runtime missing' in issue for issue in result['issues']))

    def test_unexpected_model_and_no_overwrite(self):
        bundle = self.bundle('first'); (bundle/'_internal/model.gguf').write_bytes(b'fake')
        self.assertTrue(any('Unexpected bundled GGUF' in issue for issue in self.collect(bundle)['issues']))
        with self.assertRaises(FileExistsError): self.collect(bundle)

    def test_supplement_and_invalid_source_url(self):
        self.dist.files = []
        supplement = self.evidence/'notices/python-packages/Example-1.0/LICENSE.txt'
        supplement.parent.mkdir(parents=True); supplement.write_text('official fixture', encoding='utf-8')
        result = self.collect(self.bundle('first'))
        self.assertFalse(any('No original notice' in issue for issue in result['issues']))
        self.approve(result)
        review_path = self.evidence/'review.json'
        review = json.loads(review_path.read_text()); review['source_url']='https://github.com/mrTomny/TaskTimer/tree/main'
        review_path.write_text(json.dumps(review))
        self.assertEqual(self.collect(self.bundle('second'))['status'], 'REVIEW_REQUIRED')
