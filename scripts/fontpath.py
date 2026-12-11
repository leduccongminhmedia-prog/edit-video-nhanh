"""Find the Anton font: project.json "font" > assets/fonts (bundled) > common system locations."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def find_font(pref=None, base=None):
    """pref: path from project.json "font". A relative path is tried against the project folder (base),
    the current folder and the skill folder (so "assets/fonts/Inter-Black.otf" finds the bundled font)."""
    if pref:
        tries = [pref] if os.path.isabs(pref) else [os.path.join(base, pref) if base else None, pref, os.path.join(HERE, '..', pref)]
        for c in tries:
            if c and os.path.exists(c): return os.path.abspath(c)
        print(f'CANH BAO: khong thay font "{pref}" -> dung Anton thay the', file=sys.stderr)
    cands = [
        os.path.join(HERE, '..', 'assets', 'fonts', 'Anton-Regular.ttf'),
        '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf',
        '/usr/share/fonts/truetype/anton/Anton-Regular.ttf',
        '/Library/Fonts/Anton-Regular.ttf', os.path.expanduser('~/Library/Fonts/Anton-Regular.ttf'),
        'C:/Windows/Fonts/Anton-Regular.ttf']
    for c in cands:
        if c and os.path.exists(c): return os.path.abspath(c)
    sys.exit('Khong tim thay font Anton-Regular.ttf (dat vao assets/fonts/ hoac khai "font" trong project.json)')
