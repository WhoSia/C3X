import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('check_commit_identity.py')
GOOD = ('WhoSia', '71053804+WhoSia@users.noreply.github.com')


def git(d, *a, who=GOOD, committer=None):
    c = committer or who
    env = dict(os.environ, GIT_AUTHOR_NAME=who[0], GIT_AUTHOR_EMAIL=who[1],
               GIT_COMMITTER_NAME=c[0], GIT_COMMITTER_EMAIL=c[1], GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(['git', *a], cwd=d, env=env, check=True, capture_output=True, text=True)


class IdentityTests(unittest.TestCase):
    def check(self, d, *revs):
        return subprocess.run([sys.executable, str(SCRIPT), *revs], cwd=d, capture_output=True, text=True)

    def test_detects_each_violation(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, 'init', '-q')
            git(d, 'commit', '-q', '--allow-empty', '-m', 'base')
            self.assertEqual(self.check(d, 'HEAD').returncode, 0)
            git(d, 'commit', '-q', '--allow-empty', '-m', 'x\n\nCo-Authored-By: Claude <noreply@anthropic.com>')
            self.assertEqual(self.check(d, 'HEAD~1..HEAD').returncode, 1)
            git(d, 'commit', '-q', '--allow-empty', '-m', 'y', who=('github-actions[bot]', 'bot@users.noreply.github.com'))
            r = self.check(d, 'HEAD~1..HEAD')
            self.assertEqual(r.returncode, 1); self.assertIn('(bot)', r.stderr)
            git(d, 'commit', '-q', '--allow-empty', '-m', 'z', committer=('Claude', 'claude@example.com'))
            self.assertIn('committer', self.check(d, 'HEAD~1..HEAD').stderr)

    def test_message_mode(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'm'
            f.write_text('Fix gate\n\nClaude-Session: https://claude.ai/code/x\n')
            self.assertEqual(self.check(d, '--message', str(f)).returncode, 1)
            f.write_text('Fix gate\n\nMentions Claude audit findings in prose.\n')
            self.assertEqual(self.check(d, '--message', str(f)).returncode, 0)


if __name__ == '__main__':
    unittest.main()
