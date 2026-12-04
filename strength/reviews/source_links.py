"""Resolve public Markdown citations at the measured release and the corresponding Git trees."""
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import posixpath
import re
import subprocess
from urllib.parse import quote, unquote, urlsplit

from ..resources.upstream import tree
from ..storage import ROOT, checksum, read_only


SCORE_ROOT = 'data/strength/score-tables/'
CURRENT = SCORE_ROOT + '@current/'
_HEX = re.compile(r'[0-9a-f]{40}\Z')
_SLUG = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9_.-]+\Z')
_URL = r'<[^<>\n]+>|(?:\\[() ]|[^()<>\s\\]|\((?:\\[()]|[^()\s\\])*\))+'
_LINK = re.compile(r'\]\([ \t]*(?P<url>' + _URL + r')(?=[ \t]*(?:\)|["\']))')
_REF = re.compile(r'^ {0,3}\[(?:\\.|[^\]\\])+\]:[ \t]*(?P<url>' + _URL + r')')
_HTML = re.compile(r'<(?:a|img)\b[^<>]*?\b(?:href|src)\s*=\s*(?:"(?P<dq>[^"]+)"|\'(?P<sq>[^\']+)\')', re.I)
_CODE = re.compile(r'(?<!`)(`+)(?!`)(.*?)\1(?!`)')
_FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})')


def github_repo(remote):
    if remote.startswith('git@github.com:'):
        slug = remote[len('git@github.com:'):]
    else:
        parsed = urlsplit(remote)
        if (parsed.scheme, parsed.netloc.lower()) not in {
            ('https','github.com'), ('ssh','git@github.com'), ('ssh','github.com')
        } or parsed.query or parsed.fragment:
            raise ValueError(('unsupported GitHub submodule remote', remote))
        slug = parsed.path.lstrip('/')
    slug = slug.rstrip('/').removesuffix('.git')
    if not _SLUG.fullmatch(slug) or any(s in ('.','..') for s in slug.split('/')):
        raise ValueError(('invalid upstream repository', remote))
    return slug


def _git(root, *args):
    return subprocess.check_output(['git','-C',str(root),*args])


@dataclass(frozen=True)
class Upstream:
    path: str
    repo: str
    commit: str


def _upstreams(root, measured):
    config = _git(root, 'config','--null','--blob','HEAD:.gitmodules','--get-regexp',r'^submodule\..*\.(path|url)$')
    sections = {}
    for pair in config.rstrip(b'\0').split(b'\0'):
        name, val = pair.decode('utf8').split('\n',1)
        sub, field = name.rsplit('.',1)
        sections.setdefault(sub,{})[field] = val
    paths = {v['path']:github_repo(v['url']) for v in sections.values()}
    if not set(measured) <= paths.keys():
        raise ValueError(('measured submodule missing from the parent repository', sorted(set(measured)-paths.keys())))
    records = _git(root,'ls-tree','-rz','--full-tree','HEAD','--',*paths)
    pins = {}
    for entry in records.split(b'\0'):
        if not entry:continue
        metadata, filename = entry.split(b'\t',1)
        mode, kind, revision = metadata.decode('ascii').split()
        name = filename.decode('utf8')
        if mode == '160000' and kind == 'commit' and name in paths:
            # An older score release may legitimately predate the parent checkout.
            # Never substitute the working submodule branch for its measured revision.
            sha = measured.get(name, revision)
            if not _HEX.fullmatch(sha):raise ValueError(('invalid measured commit',name,sha))
            pins[name] = Upstream(name,paths[name],sha)
    if pins.keys() != paths.keys():
        raise ValueError(('missing tracked submodule gitlink',sorted(paths.keys()-pins.keys())))
    return pins


def _transform(text, replace):
    """Visit actual link destinations, keeping labels, titles, inline code and fences intact."""
    lines=[]; fence=None
    for line in text.splitlines(keepends=True):
        mark=_FENCE.match(line)
        if fence:
            if mark and mark[1][0]==fence[0] and len(mark[1])>=len(fence) and not line[mark.end():].strip():
                fence=None
        elif mark:
            fence=mark[1]
        elif '](' in line or ']:' in line or '<a ' in line.lower() or '<img ' in line.lower():
            protected=[m.span() for m in _CODE.finditer(line)]
            matches=[m.span('url') for m in _LINK.finditer(line)]
            if match:=_REF.match(line):matches.append(match.span('url'))
            matches.extend(m.span('dq') if m['dq'] is not None else m.span('sq') for m in _HTML.finditer(line))
            # Work right to left so earlier offsets still address the original line.
            for start,end in sorted(set(matches),reverse=True):
                if any(lo<=start<hi for lo,hi in protected):continue
                url=line[start:end];angle=url.startswith('<') and url.endswith('>')
                href=url[1:-1] if angle else url
                nxt=replace(href)
                if href!=nxt:line=line[:start]+('<'+nxt+'>' if angle else nxt)+line[end:]
        lines.append(line)
    return ''.join(lines)


def _path(manuscript, href):
    u = urlsplit(href)
    if u.scheme or u.netloc or not u.path or u.path.startswith('/'):
        return None
    rel = unquote(re.sub(r'\\([() ])',r'\1',u.path),errors='strict').replace('\\','/')
    path = posixpath.normpath(posixpath.join(posixpath.dirname(Path(manuscript).as_posix()),rel))
    if path == '..' or path.startswith('../'):
        return None
    return path


class PublicationLinks:
    def __init__(self, root, edition, upstreams, origins):
        if not isinstance(edition,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',edition):
            raise ValueError(('invalid score edition',edition))
        self.root,self.edition,self.modules,self.origins = Path(root),edition,upstreams,origins
        self.repos = {}
        for sub in upstreams.values():
            self.repos.setdefault(sub.repo.casefold(),[]).append(sub)

    @classmethod
    def from_release(cls, folder, root=ROOT):
        folder,root = Path(folder),Path(root)
        ed = json.loads((folder/'release.json').read_bytes())
        source_manifest = folder/'resource-manifest.json'
        if checksum(source_manifest)!=ed['files'][source_manifest.name]['sha256']:
            raise ValueError('upstream pins differ from the selected numerical release')
        pins = json.loads(source_manifest.read_bytes())['sources']
        with closing(read_only(folder/'resource-index.sqlite3')) as db:
            origins=dict(db.execute('SELECT c.identity,r.file FROM career c JOIN resource r ON r.id=c.object_id'))
        return cls(root,ed['version'],_upstreams(root,pins),origins)

    def sources(self, references):
        result=[]
        for entry in references:
            path,mark,anchor=entry.partition('#')
            if path.startswith(CURRENT):
                tail=path[len(CURRENT):]
                if not tail or posixpath.normpath(tail)!=tail or any(x in ('..','') for x in tail.split('/')) or '\\' in tail:
                    raise ValueError(('invalid current score table',entry))
                path=SCORE_ROOT+self.edition+'/'+tail
                if not (self.root/path).is_file():raise ValueError(('no score table in this release',path))
            result.append(path+mark+anchor)
        return result

    @lru_cache(maxsize=8192)
    def _checked_path(self, module, revision, member):
        if not member or member not in tree(str((self.root/module.path).resolve()),revision):
            raise ValueError(('source absent at the locked Git commit',module.path,revision,member))
        return member

    def _subpath(self, path):
        if path is None:return None
        for name,sub in self.modules.items():
            if path.startswith(name+'/'):
                return sub,path[len(name)+1:]
        return None

    def _resolve(self, manuscript, href):
        matched=self._subpath(_path(manuscript,href))
        if not matched:return href
        sub,member=matched
        self._checked_path(sub,sub.commit,member)
        q=urlsplit(href)
        return ('https://github.com/'+sub.repo+'/blob/'+sub.commit+'/'+quote(member,safe='/')+
                ('?'+q.query if q.query else '')+('#'+q.fragment if q.fragment else ''))

    def render(self, manuscript, text):
        return _transform(text, lambda href:self._resolve(manuscript,href))

    def _check_remote(self, href):
        u=urlsplit(href)
        if u.scheme!='https' or u.netloc.lower()!='github.com':return False
        parts=u.path.lstrip('/').split('/',4)
        if len(parts)!=5 or parts[2]!='blob':return False
        slug='/'.join(parts[:2]).casefold()
        if slug not in self.repos or not _HEX.fullmatch(parts[3]):return False
        # Different local gitlinks can share one remote (including the legacy translation).
        owners=self.repos[slug]
        match=next((s for s in owners if s.commit==parts[3]),None)
        if match is None:
            # A separately authored historical upstream URL is not a current-release assertion.
            return False
        self._checked_path(match,match.commit,unquote(parts[4],errors='strict'))
        return True

    def _expected_file(self, manuscript, path):
        return self._resolve(manuscript,quote(posixpath.relpath(path,posixpath.dirname(Path(manuscript).as_posix())),safe='/'))

    def verify(self, manuscript, text, identity, references):
        """Check installed public markup, measured origins, and the live versus historical role of evidence."""
        counts=Counter()
        def visit(href):
            if self._subpath(_path(manuscript,href)):
                raise ValueError(('unpublished cross-submodule relative URL',identity,href))
            if self._check_remote(href):counts['pinned_source_links']+=1
            return href
        _transform(text,visit)
        intro=[l for l in text.splitlines() if l.startswith('本篇核对的资料见 ')]
        if len(intro)!=1:raise ValueError(('review evidence paragraph',identity))
        targets=[]
        _transform(intro[0],lambda href:targets.append(href) or href)
        files={}
        for src in dict.fromkeys(self.sources(references)):
            path,_,fragment=src.partition('#')
            files.setdefault(path,[]).extend([fragment] if fragment else [])
        expected=set()
        for path,fragments in files.items():
            href=self._expected_file(manuscript,path)
            if len(fragments)==1 and not fragments[0].startswith('/'):
                href+='#'+quote(fragments[0],safe='/-._')
            expected.add(href)
        # Relative project paths may spell balanced parentheses literally or percent-encoded.
        def canonical(h):
            local=_path(manuscript,h)
            if local is None:return h
            uri=urlsplit(h)
            return local+('?'+uri.query if uri.query else '')+('#'+uri.fragment if uri.fragment else '')
        seen={canonical(h) for h in targets}
        expected={canonical(h) for h in expected}
        if seen!=expected or len(seen)!=len(targets):
            raise ValueError(('review evidence does not match its release',identity,seen ^ expected))
        counts['current_score_table_links']=len({src.partition('#')[0] for src in references if src.startswith(CURRENT)})
        if identity in self.origins:
            wanted=canonical(self._expected_file(manuscript,self.origins[identity]))
            originals=[l for l in text.splitlines() if l.startswith('印本按 ') and '[原始资料](' in l]
            if len(originals)!=1:raise ValueError(('printed rule locator missing',identity))
            origin=[]
            _transform(originals[0],lambda h:origin.append(canonical(h)) or h)
            if origin!=[wanted]:raise ValueError(('printed source linked to the wrong file or revision',identity,wanted,origin))
        counts['reviews_with_pinned_sources']=int(counts['pinned_source_links']>0)
        counts['reviews_with_current_score_tables']=int(counts['current_score_table_links']>0)
        return counts
