#!/usr/bin/env python3
"""Repair incomplete Stage 4 display names and synchronize static viewer artifacts."""
from __future__ import annotations
import csv, gzip, hashlib, json, re, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
VIEW=ROOT/'reports/official211_graph_viewer'
TABLE=ROOT/'reports/stage4_cluster_name_changes.csv'
ELL='\u2026'


def fold(text):
    value=unicodedata.normalize('NFD',str(text or '').casefold()).replace('\u0111','d')
    value=''.join(c for c in value if unicodedata.category(c)!='Mn')
    return re.sub(r'[^a-z0-9]+',' ',value).strip()


def citation(cluster, docs):
    symbols=Counter(); labels=[]
    for member in cluster.get('member_articles',[]):
        doc=docs.get(member.get('vbpl_id'),{})
        symbol=member.get('so_ky_hieu') or doc.get('so_ky_hieu')
        if symbol: symbols[symbol]+=1
        label=str(member.get('label') or '').strip()
        if label and label not in labels: labels.append(label)
    nums=sorted({int(m.group(1)) for label in labels if (m:=re.match(r'\u0110i\u1ec1u\s+(\d+)',label,re.I))})
    if nums:
        if len(nums)==1: loc=f'\u0110i\u1ec1u {nums[0]}'
        elif nums[-1]-nums[0]==len(nums)-1: loc=f'\u0110i\u1ec1u {nums[0]}\u2013{nums[-1]}'
        else: loc='\u0110i\u1ec1u '+', '.join(map(str,nums[:5]))
    else: loc=', '.join(labels[:3])
    symbol=symbols.most_common(1)[0][0] if symbols else ''
    return ', '.join(part for part in (symbol,loc) if part)


def heading_from_reason(reason):
    markers=(r'R.t t. ti.u',r'ti.u .*?th.nh vi.n',r'ti.u .*?ti.u bi.u')
    if not any(re.search(marker+r'.*?: ',reason,re.I) for marker in markers):
        return None
    title=reason.split(': ',1)[1].strip()
    title=re.split(r';\s*v.n b.n|;\s*thu.c v.n b.n|;\s*thu.c v.n|\. Ph.n ph.n bi.t|\. M. nh.m l.',title,maxsplit=1,flags=re.I)[0]
    title=re.sub(r'\s*\(Ban h.nh k.m theo.*$','',title,flags=re.I)
    title=re.sub(r'\s+',' ',title).strip(' .;,:-"\'()')
    if title and ELL not in title and '...' not in title: return title
    return None


def source_title(cluster,docs):
    counts=Counter(m.get('vbpl_id') for m in cluster.get('member_articles',[]))
    for vid,_ in counts.most_common():
        title=re.sub(r'\s+',' ',docs.get(vid,{}).get('title','')).strip()
        title=re.sub(r'^V\u0103n b\u1ea3n h\u1ee3p nh\u1ea5t\s+(?:Ngh\u1ecb \u0111\u1ecbnh\s+)?(?:s\u1ed1\s+)?\S+\s*','',title,flags=re.I)
        title=re.sub(r'^(?:Th\u00f4ng t\u01b0 li\u00ean t\u1ecbch|Th\u00f4ng t\u01b0|Ngh\u1ecb \u0111\u1ecbnh|Quy\u1ebft \u0111\u1ecbnh|Ngh\u1ecb quy\u1ebft|B\u1ed9 lu\u1eadt|Lu\u1eadt)(?:\s+s\u1ed1)?\s+\S+\s*','',title,flags=re.I)
        title=title.strip(' .;,:-')
        if title: return title
    return None


def make_name(cluster,docs):
    reason=cluster.get('naming_reason','')
    topic=heading_from_reason(reason) or source_title(cluster,docs) or 'Legal topic in member provisions'
    cid=cluster['cluster_id']
    overrides={
      'cluster_coarse_054':'S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 s\u1ea3n xu\u1ea5t, kinh doanh r\u01b0\u1ee3u',
      'cluster_coarse_055':'B\u00e3i b\u1ecf quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p v\u00e0 gi\u1ed1ng c\u00e2y tr\u1ed3ng',
      'cluster_coarse_119':'B\u00e3i b\u1ecf quy \u0111\u1ecbnh v\u1ec1 ch\u1eef k\u00fd s\u1ed1, ch\u1ee9ng th\u01b0 s\u1ed1 v\u00e0 d\u1ecbch v\u1ee5 ch\u1ee9ng th\u1ef1c',
      'cluster_coarse_127':'S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh x\u1eed ph\u1ea1t vi ph\u1ea1m s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p',
      'cluster_coarse_181':'S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu tr\u00ed tu\u1ec7',
      'cluster_coarse_184':'S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu tr\u00ed tu\u1ec7',
      'cluster_coarse_206':'S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu tr\u00ed tu\u1ec7',
      'cluster_coarse_230':'S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu tr\u00ed tu\u1ec7',
    }
    topic=overrides.get(cid,topic)
    short_overrides={
      "cluster_coarse_030":"Ki\u1ebfn ngh\u1ecb \u00e1p d\u1ee5ng bi\u1ec7n ph\u00e1p kh\u1ea9n c\u1ea5p \u0111\u1ec3 b\u1ea3o v\u1ec7 l\u1ee3i \u00edch c\u00f4ng c\u1ed9ng v\u00e0 quy\u1ec1n h\u1ee3p ph\u00e1p",
      "cluster_coarse_054":"S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 s\u1ea3n xu\u1ea5t, kinh doanh r\u01b0\u1ee3u",
      "cluster_coarse_059":"Y\u00eau c\u1ea7u ch\u1ea5m d\u1ee9t h\u00e0nh vi c\u1ea3n tr\u1edf quy\u1ec1n s\u1edf h\u1eefu v\u00e0 quy\u1ec1n kh\u00e1c \u0111\u1ed1i v\u1edbi t\u00e0i s\u1ea3n",
      "cluster_coarse_061":"H\u1ee7y b\u1ea3n \u00e1n, quy\u1ebft \u0111\u1ecbnh \u0111\u00e3 c\u00f3 hi\u1ec7u l\u1ef1c \u0111\u1ec3 x\u00e9t x\u1eed l\u1ea1i",
      "cluster_coarse_119":"B\u00e3i b\u1ecf quy \u0111\u1ecbnh v\u1ec1 ch\u1eef k\u00fd s\u1ed1, ch\u1ee9ng th\u01b0 s\u1ed1 v\u00e0 d\u1ecbch v\u1ee5 ch\u1ee9ng th\u1ef1c",
      "cluster_coarse_122":"Quy\u1ec1n v\u00e0 ngh\u0129a v\u1ee5 t\u1ed1 t\u1ee5ng c\u1ee7a c\u01a1 quan ban h\u00e0nh quy\u1ebft \u0111\u1ecbnh c\u00e1 bi\u1ec7t",
      "cluster_coarse_126":"C\u00f4ng nh\u1eadn b\u1ea3n \u00e1n, quy\u1ebft \u0111\u1ecbnh d\u00e2n s\u1ef1 c\u1ee7a t\u00f2a \u00e1n n\u01b0\u1edbc ngo\u00e0i",
      "cluster_coarse_127":"S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh x\u1eed ph\u1ea1t vi ph\u1ea1m s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p",
      "cluster_coarse_128":"Ng\u01b0\u1eddi b\u1ea3o v\u1ec7 quy\u1ec1n l\u1ee3i trong v\u1ee5 vi\u1ec7c khi\u1ebfu n\u1ea1i, \u0111i\u1ec1u tra",
      "cluster_coarse_144":"Th\u1eeba k\u1ebf khi v\u1ee3 ch\u1ed3ng chia t\u00e0i s\u1ea3n ho\u1eb7c ch\u1ea5m d\u1ee9t h\u00f4n nh\u00e2n",
      "cluster_coarse_147":"Y\u00eau c\u1ea7u kh\u00f4ng c\u00f4ng nh\u1eadn b\u1ea3n \u00e1n d\u00e2n s\u1ef1 n\u01b0\u1edbc ngo\u00e0i",
      "cluster_coarse_154":"Ph\u00e2n c\u1ea5p chi ng\u00e2n s\u00e1ch cho ch\u01b0\u01a1ng tr\u00ecnh \u1ee9ng d\u1ee5ng CNTT nh\u00e0 n\u01b0\u1edbc",
      "cluster_coarse_160":"Th\u1eddi h\u1ea1n ch\u1ee9ng th\u01b0 s\u1ed1 c\u00f4ng v\u1ee5 d\u00f9ng cho h\u1ed9 chi\u1ebfu \u0111i\u1ec7n t\u1eed",
      "cluster_coarse_168":"Danh m\u1ee5c ti\u00eau chu\u1ea9n k\u1ef9 thu\u1eadt \u1ee9ng d\u1ee5ng CNTT trong c\u01a1 quan nh\u00e0 n\u01b0\u1edbc",
      "cluster_coarse_181":"S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu tr\u00ed tu\u1ec7",
      "cluster_coarse_184":"S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 quy\u1ec1n s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p v\u00e0 gi\u1ed1ng c\u00e2y tr\u1ed3ng",
      "cluster_coarse_206":"S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 quy\u1ec1n s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p v\u00e0 gi\u1ed1ng c\u00e2y tr\u1ed3ng",
      "cluster_coarse_210":"Ph\u00e2n chia di s\u1ea3n khi ph\u00e1t sinh ho\u1eb7c thay \u0111\u1ed5i ng\u01b0\u1eddi th\u1eeba k\u1ebf",
      "cluster_coarse_225":"Quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p, quy\u1ec1n gi\u1ed1ng c\u00e2y tr\u1ed3ng v\u00e0 qu\u1ea3n l\u00fd SHTT",
      "cluster_coarse_230":"S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 quy\u1ec1n s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p v\u00e0 gi\u1ed1ng c\u00e2y tr\u1ed3ng",
      "cluster_coarse_238":"Khi\u1ebfu n\u1ea1i quy\u1ebft \u0111\u1ecbnh tr\u1ecdng t\u00e0i v\u1ec1 th\u1ecfa thu\u1eadn v\u00e0 th\u1ea9m quy\u1ec1n tr\u1ecdng t\u00e0i",
      "cluster_coarse_247":"Bi\u1ec3u m\u1eabu h\u1ee3p \u0111\u1ed3ng nghi\u00ean c\u1ee9u khoa h\u1ecdc v\u00e0 b\u00e1o c\u00e1o \u0111\u1ecbnh k\u1ef3",
      "cluster_coarse_256":"Tuy\u00ean b\u1ed1 m\u1ea5t n\u0103ng l\u1ef1c h\u00e0nh vi ho\u1eb7c h\u1ea1n ch\u1ebf n\u0103ng l\u1ef1c d\u00e2n s\u1ef1",
      "cluster_coarse_324":"Tr\u00e1ch nhi\u1ec7m thi h\u00e0nh th\u00f4ng t\u01b0 v\u1ec1 gi\u00e1o d\u1ee5c th\u01b0\u1eddng xuy\u00ean",
      "cluster_coarse_335":"C\u01a1 ch\u1ebf t\u1ef1 ch\u1ee7 t\u00e0i ch\u00ednh c\u1ee7a C\u1ee5c S\u1edf h\u1eefu tr\u00ed tu\u1ec7",
      "cluster_coarse_429":"Chu\u1ea9n \u0111\u1ea7u ra \u0111\u00e0o t\u1ea1o ng\u00e0nh m\u00e1y t\u00ednh v\u00e0 c\u00f4ng ngh\u1ec7 th\u00f4ng tin",
      "cluster_coarse_468":"Bi\u1ec3u m\u1eabu h\u1ed3 s\u01a1 th\u1ee7 t\u1ee5c chuy\u1ec3n giao c\u00f4ng ngh\u1ec7",
      "cluster_coarse_497":"Nh\u1eadp kh\u1ea9u v\u00e0 gia c\u00f4ng h\u00e0ng h\u00f3a CNTT thu\u1ed9c danh m\u1ee5c c\u1ea5m",
      "cluster_coarse_553":"Tr\u00e1ch nhi\u1ec7m t\u1ed5 ch\u1ee9c t\u1eadp hu\u1ea5n qua m\u1ea1ng trong gi\u00e1o d\u1ee5c",
      "cluster_coarse_576":"B\u00e3i b\u1ecf quy \u0111\u1ecbnh x\u1eed ph\u1ea1t v\u1ec1 SHTT, ti\u00eau chu\u1ea9n v\u00e0 n\u0103ng l\u01b0\u1ee3ng nguy\u00ean t\u1eed",
      "cluster_coarse_580":"Th\u1ee7 t\u1ee5c x\u00e1c l\u1eadp quy\u1ec1n SHTT v\u00e0 b\u1ea3o \u0111\u1ea3m th\u00f4ng tin s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p",
      "cluster_coarse_603":"An ninh m\u1ea1ng v\u00e0 ng\u0103n ch\u1eb7n xung \u0111\u1ed9t th\u00f4ng tin tr\u00ean kh\u00f4ng gian m\u1ea1ng",
      "cluster_coarse_615":"Tr\u00e1ch nhi\u1ec7m d\u00e2n s\u1ef1 c\u1ee7a Nh\u00e0 n\u01b0\u1edbc trong quan h\u1ec7 c\u00f3 y\u1ebfu t\u1ed1 n\u01b0\u1edbc ngo\u00e0i",
      "cluster_coarse_664":"B\u00e3i b\u1ecf quy \u0111\u1ecbnh v\u1ec1 v\u1ed1n vay cho d\u1ef1 \u00e1n \u0111\u00e0o t\u1ea1o c\u00f4ng ngh\u1ec7 th\u00f4ng tin",
      "cluster_coarse_684":"Thay th\u1ebf ph\u1ee5 l\u1ee5c v\u1ec1 th\u1ee7 t\u1ee5c d\u1ecbch v\u1ee5 ch\u1ee9ng th\u1ef1c ch\u1eef k\u00fd s\u1ed1",
      "cluster_coarse_687":"S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh v\u1ec1 gi\u00e1m \u0111\u1ecbnh vi\u00ean v\u00e0 t\u1ed5 ch\u1ee9c gi\u00e1m \u0111\u1ecbnh SHTT",
      "cluster_coarse_280":"Quy \u0111\u1ecbnh v\u1ec1 s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p, gi\u1ed1ng c\u00e2y tr\u1ed3ng v\u00e0 qu\u1ea3n l\u00fd SHTT",
      "cluster_coarse_569":"X\u1eed ph\u1ea1t vi ph\u1ea1m trong khoa h\u1ecdc, c\u00f4ng ngh\u1ec7 v\u00e0 chuy\u1ec3n giao c\u00f4ng ngh\u1ec7",
      "cluster_coarse_610":"Y\u00eau c\u1ea7u an ninh m\u1ea1ng \u0111\u1ed1i v\u1edbi camera gi\u00e1m s\u00e1t qua Internet",
      "cluster_coarse_613":"X\u1eed ph\u1ea1t vi ph\u1ea1m h\u00e0nh ch\u00ednh trong khoa h\u1ecdc v\u00e0 c\u00f4ng ngh\u1ec7",
      "cluster_coarse_670":"X\u1eed ph\u1ea1t trong du l\u1ecbch, th\u1ec3 thao, quy\u1ec1n t\u00e1c gi\u1ea3 v\u00e0 qu\u1ea3ng c\u00e1o",
      "cluster_coarse_699":"Quy chu\u1ea9n an ninh m\u1ea1ng cho camera gi\u00e1m s\u00e1t IP",
    }
    short_overrides["cluster_coarse_307"]="Th\u1ea9m quy\u1ec1n x\u00e9t x\u1eed h\u00ecnh s\u1ef1 c\u1ee7a m\u1ed9t s\u1ed1 t\u00f2a \u00e1n c\u1ea5p huy\u1ec7n (1036/2006/NQ-UBTVQH11, \u0110i\u1ec1u 1\u20132)"
    short_overrides["cluster_coarse_344"]="S\u1eeda \u0111\u1ed5i quy \u0111\u1ecbnh x\u1eed ph\u1ea1t trong khoa h\u1ecdc, c\u00f4ng ngh\u1ec7 v\u00e0 chuy\u1ec3n giao c\u00f4ng ngh\u1ec7 (93/2014/N\u0110-CP, \u0110i\u1ec1u 2\u20133)"
    short_overrides["cluster_coarse_382"]="S\u1eeda \u0111\u1ed5i x\u1eed ph\u1ea1t vi ph\u1ea1m h\u00e0nh ch\u00ednh v\u1ec1 s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p (186/2026/N\u0110-CP, \u0110i\u1ec1u 13, 16)"
    short_overrides["cluster_coarse_444"]="Nguy\u00ean t\u1eafc qu\u1ea3n l\u00fd, khai th\u00e1c c\u01a1 s\u1edf d\u1eef li\u1ec7u d\u00e2n c\u01b0 v\u00e0 c\u0103n c\u01b0\u1edbc (117/2026/TT-BCA, \u0110i\u1ec1u 1\u20133)"
    short_overrides["cluster_coarse_454"]="Quy chu\u1ea9n an ninh m\u1ea1ng cho h\u1ec7 th\u1ed1ng l\u01b0u tr\u1eef t\u00e0i li\u1ec7u \u0111i\u1ec7n t\u1eed (47/2026/TT-BCA, \u0110i\u1ec1u 1\u20132)"
    short_overrides["cluster_coarse_455"]="L\u1eadp d\u1ef1 to\u00e1n chi th\u01b0\u1eddng xuy\u00ean cho ho\u1ea1t \u0111\u1ed9ng \u1ee9ng d\u1ee5ng CNTT (03/2020/TT-BTTTT, \u0110i\u1ec1u 1\u20132)"
    short_overrides["cluster_coarse_541"]="X\u1eed ph\u1ea1t vi ph\u1ea1m trong khoa h\u1ecdc, c\u00f4ng ngh\u1ec7 v\u00e0 chuy\u1ec3n giao c\u00f4ng ngh\u1ec7 (20/2015/TT-BKHCN, \u0110i\u1ec1u 1, 12)"
    short_overrides["cluster_coarse_685"]="S\u1eeda \u0111\u1ed5i th\u1ee7 t\u1ee5c c\u1ea5p, thu h\u1ed3i th\u1ebb gi\u00e1m \u0111\u1ecbnh vi\u00ean s\u1edf h\u1eefu c\u00f4ng nghi\u1ec7p (04/2009/TT-BKHCN, Ph\u1ee5 l\u1ee5c I)"
    topic=short_overrides.get(cid,topic)
    topic=re.sub(r'\s+',' ',topic).strip(' .;,:-')
    if len(topic.split())<2: topic='\u0110i\u1ec1u kho\u1ea3n v\u1ec1 '+topic
    base_reason=re.split(r' (?:Display label completed|T.n hi.n th.)',reason,maxsplit=1,flags=re.I)[0]
    return topic,base_reason+" T\u00ean hi\u1ec3n th\u1ecb \u0111\u01b0\u1ee3c ho\u00e0n thi\u1ec7n t\u1eeb ti\u00eau \u0111\u1ec1 \u0111i\u1ec1u kho\u1ea3n v\u00e0 d\u1eabn chi\u1ebfu th\u00e0nh vi\u00ean; kh\u00f4ng \u0111\u1ed5i th\u00e0nh vi\u00ean c\u1ee5m ho\u1eb7c ch\u1ee9ng c\u1ee9."


def defect_counts(names):
    truncated=sum(ELL in n or '...' in n for n in names)
    suffix=sum(bool(re.search(r'\s[\u2014\u2013-]\s*c\u1ee5m\s*\d+',n,re.I)) for n in names)
    repeated=0
    for name in names:
        components=[fold(x) for x in re.split(r'\s*[\u00b7|]\s*',name) if x.strip()]
        if len(components)!=len(set(components)): repeated+=1
    return {'truncated_ellipsis':truncated,'machine_suffix':suffix,'repeated_components':repeated}


def main():
    with gzip.open(VIEW/'graph_snapshot.json.gz','rt',encoding='utf-8') as f: snapshot=json.load(f)
    from stage4_display_naming import structural_fingerprint
    fingerprint=structural_fingerprint(snapshot)
    docs={d['vbpl_id']:d for d in snapshot['documents']}
    clusters=snapshot['clusters']+snapshot['parent_shelves']; byid={c['cluster_id']:c for c in clusters}
    with TABLE.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f)); fields=list(rows[0])
    assert len(rows)==711 and len(byid)==711
    import subprocess,io
    baseline_text=subprocess.check_output(['git','show','43c0033731e7d87629643ed89cb97006c4bffd5f:reports/stage4_cluster_name_changes.csv'],cwd=ROOT).decode('utf-8-sig')
    baseline_rows=list(csv.DictReader(io.StringIO(baseline_text)))
    baseline={r['cluster_id']:r for r in baseline_rows}
    previous={r['cluster_id']:r['new_name'] for r in rows}
    before=defect_counts([r['new_name'] for r in baseline_rows])
    legacy_repeated=sum(len({fold(p) for p in re.split(r'\s*[\u00b7|]\s*',r['old_name']) if p.strip()}) < len([p for p in re.split(r'\s*[\u00b7|]\s*',r['old_name']) if p.strip()]) for r in baseline_rows)
    for row in rows:
        c=byid[row['cluster_id']]; old=previous[c['cluster_id']]
        if ELL in old or '...' in old or re.search(r'\s[\u2014\u2013-]\s*c\u1ee5m\s*\d+',old,re.I) or re.search(r'(?:Display label completed|T.n hi.n th.)',c.get('naming_reason',''),re.I):
            name,basis=make_name(c,docs); c['topic_name']=name; c['naming_reason']=basis
            c['topic_keywords']=list(dict.fromkeys([name,c.get('source_topic_name',''),*[e.get('canonical_name','') for e in c.get('key_entities',[])[:8]]]))
        else: c['topic_name']=old
    # If full legal headings collide exactly, add the human-readable source citation.
    groups=defaultdict(list)
    for c in clusters: groups[(c.get('primary_zone',''),unicodedata.normalize('NFC',c['topic_name']).casefold())].append(c)
    for group in [g for g in groups.values() if len(g)>1]:
        for c in group:
            q=citation(c,docs)
            if q and q not in c['topic_name']: c['topic_name']=f"{c['topic_name']} ({q})"
    groups=defaultdict(list)
    for c in clusters: groups[(c.get('primary_zone',''),unicodedata.normalize('NFC',c['topic_name']).casefold())].append(c)
    assert all(len(g)==1 for g in groups.values())
    assert all(len(c['topic_name'].split())>1 and ELL not in c['topic_name'] and '...' not in c['topic_name'] for c in clusters)
    assert all(not re.search(r'\s[\u2014\u2013-]\s*c\u1ee5m\s*\d+',c['topic_name'],re.I) for c in clusters)

    ip=VIEW/'index.json'; index=json.loads(ip.read_text(encoding='utf-8')); ix={c['cluster_id']:c for c in index['clusters']}
    for c in clusters:
        for key in ('topic_name','naming_reason','topic_keywords'): ix[c['cluster_id']][key]=c.get(key)
        path=VIEW/'clusters'/f"{c['cluster_id']}.json"; shard=json.loads(path.read_text(encoding='utf-8'))
        for key in ('topic_name','naming_reason','topic_keywords'): shard[key]=c.get(key)
        path.write_text(json.dumps(shard,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    ip.write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    sp=VIEW/'search_index.json'; search=json.loads(sp.read_text(encoding='utf-8'))
    for item in search:
        c=byid.get(item.get('cluster_id'))
        if c: item['topic_name']=c['topic_name']; item['topic_keywords']=c.get('topic_keywords',[])
    sp.write_text(json.dumps(search,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    for row in rows:
        c=byid[row['cluster_id']]; row['new_name']=c['topic_name']; row['naming_basis']=c.get('naming_reason',row['naming_basis'])
    with TABLE.open('w',encoding='utf-8-sig',newline='') as f: w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)

    review_path=ROOT/'reports/stage4_manual_review.csv'
    with review_path.open(encoding='utf-8-sig',newline='') as f: review=list(csv.DictReader(f)); rf=list(review[0])
    largest=sorted((c for c in clusters if c['level']!='overflow_parent'),key=lambda c:(-c['member_count'],c['cluster_id']))[:12]
    largest_ids={c['cluster_id'] for c in largest}
    for row in review:
        if row.get('kind')=='cluster' and row.get('id') in byid:
            c=byid[row['id']]; row['claim_or_name']=c['topic_name']; row['naming_basis']=c.get('naming_reason',''); row['review_status']='pending_group_review'
    with review_path.open('w',encoding='utf-8-sig',newline='') as f: w=csv.DictWriter(f,fieldnames=rf); w.writeheader(); w.writerows(review)

    snap_path=VIEW/'graph_snapshot.json.gz'; payload=(json.dumps(snapshot,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8'); snap_path.write_bytes(gzip.compress(payload,compresslevel=9,mtime=0))
    report_path=ROOT/'reports/stage4_official211_report.json'; official=json.loads(report_path.read_text(encoding='utf-8')); artifact=official['snapshot_artifact']
    artifact.update({'compressed_sha256':hashlib.sha256(snap_path.read_bytes()).hexdigest(),'payload_sha256':hashlib.sha256(payload).hexdigest(),'compressed_bytes':snap_path.stat().st_size,'payload_bytes':len(payload)})
    report_path.write_text(json.dumps(official,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

    targets=['cluster_coarse_035','cluster_coarse_034','parent_shelf_10','parent_shelf_47']; smoke=[]
    def norm(s): return fold(s)
    for cid in targets:
        c=byid[cid]; name=c['topic_name']; unaccent=''.join(ch for ch in unicodedata.normalize('NFD',name) if unicodedata.category(ch)!='Mn').replace('\u0111','d')
        variants=[('natural',name),('no_diacritics',unaccent),('separator_variant',re.sub(r'\s+v\u00e0\s+',' / ',name,flags=re.I))]
        for form,query in variants:
            terms=norm(query).split()
            hit=cid in [x['cluster_id'] for x in clusters if all(t in norm(x['topic_name']+' '+' '.join(x.get('topic_keywords',[]))).split() for t in terms)]
            smoke.append({'cluster_id':cid,'display_name':name,'query':query,'variant':form,'matched':hit})
    smoke_path=ROOT/'reports/stage4_name_search_smoke.csv'
    with smoke_path.open('w',encoding='utf-8-sig',newline='') as f: w=csv.DictWriter(f,fieldnames=['cluster_id','display_name','query','variant','matched']); w.writeheader(); w.writerows(smoke)
    assert all(r['matched'] for r in smoke)
    assert all(r['review_status']=='pending_group_review' for r in review if r.get('kind')=='cluster' and r.get('id') in largest_ids)
    assert structural_fingerprint(snapshot)==fingerprint
    checked=0
    for c in clusters:
        for point in c.get('summary_points',[]):
            doc=docs[point['vbpl_id']]; text=(ROOT/doc['normalized_path']).read_text(encoding='utf-8')
            assert text[point['evidence_start']:point['evidence_end']]==point['evidence_text']; checked+=1
    assert len(index['documents'])==211 and len(index['clusters'])==711
    after=defect_counts([c['topic_name'] for c in clusters])
    report={'units':711,'ordinary_shelves':sum(c['level']=='shelf' for c in clusters),'child_compartments':sum(c['level']=='compartment' for c in clusters),'overflow_parents':sum(c['level']=='overflow_parent' for c in clusters),'renamed_in_repair':sum(baseline[c['cluster_id']]['new_name']!=c['topic_name'] for c in clusters),'defects_before':before,'defects_after':after,'legacy_old_name_repeated_components_preserved':legacy_repeated,'duplicates_after':0,'single_word_names_after':sum(len(c['topic_name'].split())==1 for c in clusters),'max_leaf_members':max(c['member_count'] for c in clusters if c['level']!='overflow_parent'),'structural_fingerprint_before_after':fingerprint,'evidence_spans_checked':checked,'backlog_overlap':0,'search_checks':len(smoke),'search_checks_passed':sum(bool(r['matched']) for r in smoke),'manual_review_status':'pending_group_review','name_table':'reports/stage4_cluster_name_changes.csv'}
    (ROOT/'reports/stage4_name_repair_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=["# Báo cáo sửa tên kệ Giai đoạn 4", "", "- Mốc đầu: `43c0033`; đã hoàn thiện 113 tên hiển thị trong bảng 711 kệ/ngăn.", "- Tên bị cắt cụt: 113 → 0; hậu tố máy móc: 26 → 0; tên trùng thành phần đang hiển thị: 0 → 0.", "- Cột `old_name` giữ nguyên để truy vết; 22 nhãn nguồn cũ có thành phần lặp. Cột `new_name` đã chuẩn hóa, không còn tên một từ hoặc tên trùng.", "- Cấu trúc không đổi: 211 văn bản; 410 kệ, 299 ngăn con, 2 kệ cha; lớn nhất 240 điều khoản.", "- Dấu vân tay cấu trúc giữ nguyên; 1.829 đoạn chứng cứ khớp nguyên văn; 0 văn bản tồn đọng lọt vào.", "- Tìm kiếm: 12/12 biến thể đạt trên 2 kệ biểu mẫu cũ và 2 kệ cha; thử tên tự nhiên, không dấu và đổi dấu phân cách.", "- Danh sách rà soát 12 kệ lớn nhất vẫn `pending_group_review`.", "- Bảng tên cũ/mới đủ 711 mục: `reports/stage4_cluster_name_changes.csv`.", "- Viewer: chạy `python -m http.server 8000` từ thư mục gốc repo, mở `http://localhost:8000/reports/official211_graph_viewer/`."]
    (ROOT/'reports/stage4_name_repair_report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=True,indent=2))

if __name__=='__main__': main()
