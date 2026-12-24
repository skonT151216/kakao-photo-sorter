import re, sys
t = open('CHANGES.md', encoding='utf-8').read(); m = re.search(r'(?ms)^## %s\s*\n(.*?)(?=^## |\Z)' % re.escape(sys.argv[1]), t)
if not m or not m[1].strip(): sys.exit(1)
open(sys.argv[2], 'w', encoding='utf-8').write(m[1].strip() + '\n')
