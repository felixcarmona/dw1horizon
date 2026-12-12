"""Reading File City's Shell News board sets the flags of Horizon's issues (the pages are in the base reading loop)."""
from types import SimpleNamespace
import unittest

from test_factory import handler
from test_story import Counter

BOARD = 'story/mods/what-the-island-forgot/arcs/news/board.py'


class Narrator:
    def say(self, *pages): pass
    def choose(self, **options): return 'stop'


class NewsBoard(unittest.TestCase):
    def read(self, residents=(), **flags):
        env = {n: Counter() for n in ('shellmon_newspaper_started', 'myotismon_freed', 'news_kiwimon', 'news_hawkmon')}
        for name, value in flags.items():
            env[name].set(value)
        env.update(NINE='9', TEN='10', page=lambda *rows: ' '.join(rows), dws=lambda s: None, narrator=Narrator(), recruited=set(residents).__contains__, Species=SimpleNamespace(Kiwimon='k', Birdramon='b', Hawkmon='h'))
        handler(BOARD, 'board_news', env)()
        return env

    def test_lone_lookout_flag(self):
        self.assertTrue(self.read(residents={'b'})['news_hawkmon'])

    def test_kiwimon_flag_after_myotismon_is_freed(self):
        self.assertTrue(self.read(myotismon_freed=True)['news_kiwimon'])
        self.assertFalse(self.read()['news_kiwimon'])

    def test_no_flag_once_they_live_in_the_city(self):
        env = self.read(residents={'b', 'h', 'k'}, myotismon_freed=True)
        self.assertFalse(env['news_hawkmon'])
        self.assertFalse(env['news_kiwimon'])


if __name__ == '__main__':
    unittest.main()
