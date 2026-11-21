import sys, lupa
from lupa import LuaRuntime
def load(path):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('function _(s) return s end')
    lua.execute(open(path, encoding='utf-8').read())
    return lua.globals().data()
def walk(node, out, depth=0):
    out.append((depth, node['name'], node['mesh'] if node['mesh'] else ''))
    ch = node['children']
    if ch:
        for i in range(1, len(ch)+1): walk(ch[i], out, depth+1)
    return out
if __name__ == '__main__':
    d = load(sys.argv[1]); lod = int(sys.argv[2]) if len(sys.argv)>2 else 1
    for i,(dep,n,m) in enumerate(walk(d['lods'][lod]['node'], [])): print(i, '  '*dep+n, m.split('/')[-1])
