"""Compare this shared Mega module (b2tools/megas/) with the other project's copy: HoennB2 and SisterProjectA vendor the same
files (HoennB2 notes/MEGA_EVOLUTION_RESEARCH.md section 14.6). Read-only.

    python3 b2tools/megas/megas_sync_check.py [OTHER_REPO]

OTHER_REPO: the other project's checkout (default: the sibling SisterProjectA or HoennB2 of this one; MEGAS_OTHER also works).
Exit 0 when every file is the same in both; 1 when a file differs or is missing on one side (each is listed); 2 when the
other repo has no b2tools/megas/ yet (SisterProjectA until its session vendors the module: its own copy lives in
src/code/megas*.c and b2tools/patches/kanto_megas.py)."""
import hashlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
SKIP = {'__pycache__', '.DS_Store'}


def files(d):
    return sorted(f for f in os.listdir(d) if f not in SKIP and os.path.isfile(os.path.join(d, f)))


def digest(p):
    return hashlib.sha1(open(p, 'rb').read()).hexdigest()


def main(argv):
    other = argv[0] if argv else os.environ.get('MEGAS_OTHER')
    if not other:
        name = 'SisterProjectA' if os.path.basename(REPO) != 'SisterProjectA' else 'HoennB2'
        other = os.path.join(os.path.dirname(REPO), name)
    od = os.path.join(other, 'b2tools', 'megas')
    if not os.path.isdir(od):
        print(f'{od}: no shared Mega module there yet (nothing to compare)')
        return 2
    a, b = set(files(HERE)), set(files(od))
    bad = [f'only here: {f}' for f in sorted(a - b)] + [f'only in {other}: {f}' for f in sorted(b - a)]
    bad += [f'differs: {f}' for f in sorted(a & b) if digest(os.path.join(HERE, f)) != digest(os.path.join(od, f))]
    print('\n'.join(bad) or f'{len(a)} files, the same in {REPO} and {other}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
