// The web engine's C module (tools/native, built for Pyodide by web/enginebuild/native.py) against the Python functions
// it replaces, in Pyodide, loaded as a worker of the page loads it: the checkout's tools/ Python files, content/tables/
// (mmd reads the species tables) and the module written into Pyodide's memory file system (FS.writeFile), then imported
// from there.
//
//   node web/enginebuild/native_check.mjs PYODIDE_DIR CHECKOUT MODULE [test_equivalence.py arguments...]
//
// Runs tools/native/test_equivalence.py (default --random 2000) and exits with its code: 0 only when the module loaded
// (its sources' hash matched) and every result had the same bits as Python's.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { basename, join, relative } from 'node:path';

const [pyodide, checkout, module, ...rest] = process.argv.slice(2);
if (!module) {
  console.error('usage: node native_check.mjs PYODIDE_DIR CHECKOUT MODULE [test_equivalence.py arguments...]');
  process.exit(2);
}
const args = rest.length ? rest : ['--random', '2000'];
const { loadPyodide } = createRequire(import.meta.url)(join(pyodide, 'pyodide.js'));
const py = await loadPyodide({ indexURL: pyodide + '/', env: { PYTHONDONTWRITEBYTECODE: '1' } });
const ROOT = '/check';
const put = (rel, bytes) => {
  const p = `${ROOT}/${rel}`;
  py.FS.mkdirTree(p.slice(0, p.lastIndexOf('/')));
  py.FS.writeFile(p, bytes, { canOwn: true });
};
let n = 0;
function walk(d, keep) {
  for (const name of readdirSync(d)) {
    const p = join(d, name);
    if (name === '__pycache__' || name.startsWith('dwnative.')) continue;
    if (statSync(p).isDirectory()) walk(p, keep);
    else if (keep(name)) { put(relative(checkout, p), readFileSync(p)); n++; }
  }
}
walk(join(checkout, 'tools'), (name) => name.endsWith('.py'));
walk(join(checkout, 'content', 'tables'), () => true);
put(`tools/${basename(module)}`, readFileSync(module));
py.globals.set('ARGS', py.toPy(args));
const code = py.runPython(`
import os, runpy, sys
sys.dont_write_bytecode = True
os.chdir(${JSON.stringify(ROOT)})
sys.argv = ['tools/native/test_equivalence.py'] + list(ARGS)
sys.path.insert(0, ${JSON.stringify(ROOT)})
code = 0
try:
    runpy.run_path(sys.argv[0], run_name='__main__')
except SystemExit as e:
    if e.code not in (None, 0):
        print(e.code if not isinstance(e.code, int) else f'exit {e.code}')
        code = 1
except BaseException:
    import traceback
    traceback.print_exc(file=sys.stdout)
    code = 1
code`);
console.log(`native_check: ${n} files and ${basename(module)} in Pyodide ${py.version}: ${code ? 'FAILED' : 'same bits'}`);
process.exit(code);
