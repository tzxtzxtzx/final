"""Check that transcription mistakes fail without changing the actual manuscript."""
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_manuscript as vm


class ManuscriptTests(unittest.TestCase):
    def test_published_files(self):
        vm.main()

    def test_wrong_number(self):
        text = Path('thesis/draft.md').read_text(encoding='utf8')
        rows = vm.table(text, '5-6')
        with self.assertRaisesRegex(ValueError, '5-6 row 3'):
            vm.compare(text.replace('+16.72', '+16.27'), '5-6', rows)

    def test_missing_negative_sign(self):
        text = Path('thesis/proposal.md').read_text(encoding='utf8')
        with self.assertRaisesRegex(ValueError, '1-1 row 3'):
            vm.compare(text.replace('−6.46', '6.46'), '1-1', vm.table(text, '1-1'))

    def test_word_mismatch(self):
        text = Path('thesis/proposal.md').read_text(encoding='utf8')
        with patch.object(Path, 'read_text', return_value=text.replace('+16.72', '+16.27')):
            with self.assertRaisesRegex(ValueError, 'proposal table 1'):
                vm.manuscript('proposal')


if __name__ == '__main__':
    unittest.main()
