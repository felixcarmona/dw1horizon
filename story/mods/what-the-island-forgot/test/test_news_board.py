"""Horizon's Shell News reads on File City's board and from Shellmon's talk with the same flags: each issue is told once."""
from types import SimpleNamespace
import unittest

from test_factory import Dummy, handler
from test_story import Counter

BOARD = 'story/mods/what-the-island-forgot/arcs/news/board.py'
TALK = 'story/mods/what-the-island-forgot/arcs/news/shellmon.py'
FLAGS = ('shellmon_newspaper_started', 'root1', 'root2', 'root3', 'm3_archive', 'myotismon_freed',
         'news_r1', 'news_r2', 'news_r3', 'news_m3', 'news_kiwimon', 'news_hawkmon')


class NewsBoard(unittest.TestCase):
    def scene(self, residents=(), **flags):
        env = {name: Counter() for name in FLAGS}
        for name, value in flags.items():
            env[name].set(value)
        said = []

        class Narrator:
            def say(self, *pages): said.append(pages[0])

        env.update(narrator=Narrator(), say=lambda *pages: said.append(pages[0]),
                   recruited=set(residents).__contains__,
                   Species=SimpleNamespace(Kiwimon='k', Birdramon='b', Hawkmon='h'))
        return env, said

    def test_hawkmon_news_is_on_the_board_and_sets_its_flag(self):
        env, said = self.scene(residents={'b'}, shellmon_newspaper_started=True)
        handler(BOARD, 'board_news', env)()
        self.assertEqual(len(said), 1)
        self.assertIn('lone lookout', said[0])
        self.assertTrue(env['news_hawkmon'])

    def test_every_issue_once_in_order(self):
        env, said = self.scene(residents={'b'}, shellmon_newspaper_started=True, root1=True, root2=True,
                               root3=True, m3_archive=True, myotismon_freed=True)
        board = handler(BOARD, 'board_news', env)
        board()
        self.assertEqual(len(said), 6)
        for name in ('news_r1', 'news_r2', 'news_r3', 'news_m3', 'news_kiwimon', 'news_hawkmon'):
            self.assertTrue(env[name], name)
        board()
        self.assertEqual(len(said), 6, 'read issues are not printed again')

    def test_nothing_due_prints_nothing(self):
        env, said = self.scene(shellmon_newspaper_started=True)
        handler(BOARD, 'board_news', env)()
        self.assertEqual(said, [])

    def test_recruited_hawkmon_or_kiwimon_has_no_news(self):
        env, said = self.scene(residents={'b', 'h', 'k'}, shellmon_newspaper_started=True, myotismon_freed=True)
        handler(BOARD, 'board_news', env)()
        self.assertEqual(said, [])

    def test_talk_first_then_board_is_silent(self):
        env, said = self.scene(residents={'b'}, shellmon_newspaper_started=True)
        handler(TALK, 'hawkmon_ledge', env)()
        self.assertEqual(len(said), 1)
        handler(BOARD, 'board_news', env)()
        self.assertEqual(len(said), 1)


if __name__ == '__main__':
    unittest.main()
