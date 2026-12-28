"""tools/malloc_audit.py: the 0.0.15 Look page's unchecked malloc3 (and the partner texture's, unchecked since the original
game) fail; the checks the fix added pass; comments and declarations are not calls."""
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
import malloc_audit as ma  # noqa: E402

# the hunks of the fix, as they were before it (the '-' lines and their context)
LOOK_BEFORE = '''int32_t lookTamerLoad(void *component)
{
	modSmoothMapReset();
	texture = malloc3(0x4800);
	readFileSectors(TAMER_LOOK_FILE, texture, tim, 9);
	uploadModelTexture(texture, component);
	free3(texture);
}
void loadDigimonTexture(int32_t digiType, char *path)
{
	buffer = walkSwapping ? PARTNER_MODEL_BUFFER : malloc3(0x4800);

	readFileSectors(file, buffer, sector, sectors);
}
'''
LOOK_AFTER = '''int32_t lookTamerLoad(void *component)
{
	texture = lookTexture();
	if (texture == NULL) {
		return 0;
	}
}
void loadDigimonTexture(int32_t digiType, char *path)
{
	buffer = walkSwapping ? PARTNER_MODEL_BUFFER : malloc3(0x4800);
	if (buffer == NULL) { /* MOD: no room */
		return;
	}
	readFileSectors(file, buffer, sector, sectors);
	if (!lookPageFile || (head = malloc3(0x800)) == NULL) {
		return;
	}
}
'''


def run(source, known=None):
    with tempfile.TemporaryDirectory() as tree:
        (pathlib.Path(tree) / 'src').mkdir()
        (pathlib.Path(tree) / 'src/a.c').write_text(source)
        (pathlib.Path(tree) / 'include').mkdir()
        return ma.check(tree, known or {})[1]


class MallocAudit(unittest.TestCase):
    def test_the_look_page_before_its_fix_fails(self):
        errors = run(LOOK_BEFORE)
        self.assertEqual(len(errors), 2)
        self.assertIn('texture', errors[0])
        self.assertIn('buffer', errors[1])

    def test_the_fix_passes(self):
        self.assertEqual(run(LOOK_AFTER), [])

    def test_a_listed_call_passes(self):
        self.assertEqual(run('void f(void) { p = malloc3(8); *p = 1; }', {'src/a.c: p': 'why'}), [])

    def test_comments_strings_and_declarations_are_not_calls(self):
        self.assertEqual(run('void *malloc3(uint32_t size);\n/* x = malloc3(4); */\n// y = malloc3(4);\n'
                             'char *s = "z = malloc3(4)";\n'), [])

    def test_a_returned_result_is_listed_by_the_word_return(self):
        self.assertEqual(len(run('void *f(void) { return malloc3(8); }')), 1)
        self.assertEqual(run('void *f(void) { return malloc3(8); }', {'src/a.c: return': 'callers check'}), [])

    def test_a_check_far_below_does_not_count(self):
        self.assertEqual(len(run('void f(void) {\n p = malloc3(8);\n' + ' x();\n' * 12 + ' if (p == NULL) return;\n}')), 1)


if __name__ == '__main__':
    unittest.main()
