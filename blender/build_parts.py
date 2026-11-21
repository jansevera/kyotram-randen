"""Build the Kyotram as separate named parts (build_kyotram.py without its final join) for the TF2 export.
Run: python build_parts.py   ->  /tmp/claude-0/work/kyotram_parts.blend"""
import os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_kyotram.py')).read()
src = src[:src.index('# join everything into one object')]
src += "\nbpy.ops.wm.save_as_mainfile(filepath='/tmp/claude-0/work/kyotram_parts.blend')\n"
exec(compile(src, 'build_kyotram.py', 'exec'))
