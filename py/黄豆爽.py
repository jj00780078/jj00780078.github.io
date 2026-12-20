# -*- coding: utf-8 -*-
# ============================================================================
# 黄豆爽AI（aiselifan.xyz）默影视单文件 Python 源   huangdoushuang_spider.py
# ----------------------------------------------------------------------------
# 由海阔规则 HD（var HD = {...}）移植。站点只有 id=20 一个片库（AI短剧）。
#
#   首页      /                                    卡片 24 部/屏（DOM 里每卡重复一次）
#   列表      /index.php/vod/type/id/20.html        24 部/页，文案「共3490部 / 1/146页」
#             翻页  /page/N.html
#             筛选  /class/{类型}、/year/{年份}、/by/{hits|score|rnd}
#   热榜      /index.php/label/rank.html
#   搜索      /index.php/vod/search/page/{页}/wd/{关键词}.html
#             兜底  /index.php/ajax/suggest?mid=1&wd={关键词}  JSON: list[id,name,pic]
#   详情      /index.php/vod/detail/id/{id}.html
#             标题 h1「《片名》」、og:image/首个封面、更新：日期、人气、主演、简介
#             选集 #episodes 内 a[href=/index.php/vod/play/id/{id}/sid/{S}/nid/{N}.html]
#   播放      /index.php/vod/play/id/{id}/sid/{S}/nid/{N}.html
#             player_aaaa={url,encrypt}，encrypt 0 明文 / 1 urldecode / 2 base64+urldecode
#
# 与原海阔规则的差异（都是壳能力差异，不是链路差异）：
#   1) 原规则首页是 banner/nav/多板块的 hiker 界面，TVBox 无对应物 → 首页只出卡片，
#      「精选/最近更新/人气热榜」由分类「AI短剧」「人气热榜」承接。
#   2) 原规则筛选用 getMyVar/setMyVar + stateUrl 刷新，这里改为标准 filter/extend。
#   3) 原规则点播用 $(url).lazyRule 现取现播，这里 detailContent 只列集，播放哪集解析哪集。
#   4) 原规则的 hero/搜索框 webview 属界面层，已去掉。
#
# 形态：单文件、纯标准库（urllib/re/ssl/json）、Py2/Py3 兼容、
#       T4 规范（class Spider(BaseSpider) + 类外 def 转发 + 四级基类兼容导入）。
#
# 用法：py 放默影视 py 目录（UTF-8 无 BOM），api 填 csp_huangdoushuang_spider，type 用 3
# ============================================================================

import json
import re
import ssl
import sys
import time
import traceback

try:  # Py3
    from urllib.request import Request, urlopen
    from urllib.error import HTTPError
    from urllib.parse import quote, unquote
    _PY3 = True
except Exception:  # Py2
    from urllib2 import Request, urlopen, HTTPError
    from urllib import quote, unquote
    _PY3 = False


# ---------------------------------------------------------------- 基类（四级兼容）
try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base import Spider as BaseSpider
    except Exception:
        try:
            from spider import Spider as BaseSpider
        except Exception:
            class BaseSpider(object):
                def getName(self): return ''
                def init(self, extend=''): return None
                def homeContent(self, filter=False): return {}
                def homeVideoContent(self): return {}
                def categoryContent(self, tid, pg='1', filter=False, extend=''): return {}
                def detailContent(self, ids): return {}
                def searchContent(self, key, quick=False, pg='1'): return {}
                def playerContent(self, flag='', id='', vipFlags=''): return {}
                def liveContent(self, url=''): return ''
                def localProxy(self, param): return [404, 'text/plain', '']
                def isVideoFormat(self, url): return False
                def manualVideoCheck(self): return False
                def destroy(self): return None


# ---------------------------------------------------------------- 常量
NAME = '黄豆爽AI'
DEF_HOST = 'https://aiselifan.xyz'
TYPE_ID = '20'          # 站点唯一片库分类
UA = ('Mozilla/5.0 (Linux; Android 13; SM-S9080) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')

# 站点筛选栏实测（无数据的 总裁 / 古装 / 2025 及更早已剔除）
CLASSES = ['全部', '短剧', '都市', '奇幻', '系统', '穿越',
           '科幻', '悬疑', '漫剧', '重生', '逆袭', '复仇']
YEARS = ['全部', '2026']
SORTS = [['', '最新更新'], ['hits', '当前热播'], ['score', '高分推荐'], ['rnd', '随机推荐']]

# 盒子分类入口
TV_CLASSES = [['20', 'AI短剧'], ['rank', '人气热榜']]

# 卡片：<a class="poster" href="/index.php/vod/play/id/2006/sid/1/nid/1.html" title="《xx》">
#         <img src=".." alt="《xx》"><i class="poster-tag">更新至04集</i></a>
CARD_RE = re.compile(
    r'<a[^>]*\bhref="([^"]*/vod/play/id/(\d+)/sid/(\d+)/nid/(\d+)\.html)"[^>]*>([\s\S]*?)</a>',
    re.I)
EP_ALL_RE = re.compile(
    r'<a[^>]*\bhref="[^"]*/vod/play/id/(\d+)/sid/(\d+)/nid/(\d+)\.html"[^>]*>([\s\S]*?)</a>',
    re.I)
IMG_RE = re.compile(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', re.I)
ALT_RE = re.compile(r'alt=["\']([^"\']+)["\']', re.I)
CT_RE = re.compile(r'<a[^>]*class="[^"]*card-title[^"]*"[^>]*>([\s\S]*?)</a>', re.I)
TAG_RE = re.compile(r'<i[^>]*class="[^"]*poster-tag[^"]*"[^>]*>([\s\S]*?)</i>', re.I)
NOTE_RE = re.compile(r'(更新至\s*\d+\s*集|全\s*\d+\s*集|完结)')
PAGES_RE = re.compile(r'共\s*(\d+)\s*部\s*/\s*\d+\s*/\s*(\d+)\s*页')
PAGES_RE2 = re.compile(r'(\d+)\s*/\s*(\d+)\s*页')
HTML_TAG_RE = re.compile(r'<[^>]+>')

try:  # 壳内证书链常不全，统一免校验
    _CTX = ssl.create_default_context()
    _CTX.check_hostname = False
    _CTX.verify_mode = ssl.CERT_NONE
except Exception:
    _CTX = None


# ---------------------------------------------------------------- 工具
def _s(v):
    if v is None:
        return ''
    if isinstance(v, bytes):
        try:
            return v.decode('utf-8', 'replace')
        except Exception:
            return str(v)
    return str(v)


def _text(raw):
    """解码：utf-8 → gbk → gb18030 → 兜底替换"""
    if not raw:
        return ''
    for enc in ('utf-8', 'gbk', 'gb18030'):
        try:
            return raw.decode(enc)
        except Exception:
            pass
    try:
        return raw.decode('utf-8', 'replace')
    except Exception:
        return ''


def _open(url, headers=None, timeout=20):
    """返回 (状态码, 原始字节)；异常一律 (0, b'')"""
    try:
        req = Request(url, headers=headers or {'User-Agent': UA})
        if _CTX is not None:
            resp = urlopen(req, timeout=timeout, context=_CTX)
        else:
            resp = urlopen(req, timeout=timeout)
        try:
            code = getattr(resp, 'code', 200) or 200
        except Exception:
            code = 200
        return code, resp.read()
    except HTTPError as e:
        try:
            return e.code, e.read()
        except Exception:
            return getattr(e, 'code', 0), b''
    except Exception:
        return 0, b''


def _clean(s):
    """去标签 + 反转义 + 压空白"""
    s = HTML_TAG_RE.sub(' ', _s(s))
    s = (s.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&quot;', '"')
          .replace('&#39;', "'").replace('&lt;', '<').replace('&gt;', '>'))
    return re.sub(r'\s+', ' ', s).strip()


def _name(s):
    """片名去书名号"""
    return _clean(s).replace('《', '').replace('》', '').strip()


def _q(s):
    s = _s(s)
    try:
        return quote(s.encode('utf-8') if not _PY3 else s, safe='')
    except Exception:
        return s


def _abs(u, host=DEF_HOST):
    u = _s(u).strip()
    if not u:
        return ''
    if u.startswith('//'):
        return 'https:' + u
    if re.match(r'^https?://', u, re.I):
        return ('https://' + u[7:]) if u.lower().startswith('http://') else u
    if u.startswith('/'):
        return host + u
    return host + '/' + u


def _ext_val(extend, key):
    """从 extend 取筛选值：dict / list / JSON 串 / 'class=都市&year=2026' 都兼容"""
    if not extend:
        return ''
    v = ''
    try:
        if isinstance(extend, dict):
            v = extend.get(key) or ''
        elif isinstance(extend, (list, tuple)):
            for d in extend:
                if isinstance(d, dict) and d.get(key):
                    v = d.get(key)
                    break
        else:
            s = _s(extend).strip()
            if s.startswith('{'):
                try:
                    d = json.loads(s)
                    if isinstance(d, dict):
                        v = d.get(key) or ''
                except Exception:
                    v = ''
            elif s:
                m = re.search(r'(?:^|[&;,\s])%s=([^&;,\s]+)' % re.escape(key), s)
                if m:
                    v = unquote(m.group(1))
    except Exception:
        v = ''
    if isinstance(v, (list, tuple)):
        v = v[0] if v else ''
    v = _s(v).strip()
    return '' if v in ('全部', 'all', '0') else v


def _cards(h):
    """列表/首页/热榜/搜索卡片 → 标准 vod 字段（同一张卡在 DOM 里出现两次，按 id 去重）"""
    items, seen = [], {}
    if not h:
        return items
    for m in CARD_RE.finditer(h):
        vid, inner = m.group(2), m.group(5)
        if vid in seen:
            continue
        im = IMG_RE.search(inner)
        if not im:
            continue
        seen[vid] = 1

        title = ''
        am = ALT_RE.search(inner)
        if am:
            title = _name(am.group(1))
        if not title:
            tm = CT_RE.search(inner)
            title = _name(tm.group(1)) if tm else ''
        if not title:
            title = _name(inner)
        if not title or '立即播放' in title:
            continue

        remark = ''
        tg = TAG_RE.search(inner)
        if tg:
            remark = _clean(tg.group(1))
        if not remark:
            nm = NOTE_RE.search(_clean(inner))
            remark = nm.group(1).replace(' ', '') if nm else ''

        items.append({
            'vod_id': vid,
            'vod_name': title,
            'vod_pic': _abs(im.group(1)),
            'vod_remarks': remark,
            'vod_content': '',
        })
    return items


def _pagecount(h):
    s = _s(h)
    m = PAGES_RE.search(s) or PAGES_RE2.search(s)
    if m:
        try:
            return max(1, int(m.group(2)))
        except Exception:
            pass
    return 1


def _total(h):
    m = PAGES_RE.search(_s(h))
    if m:
        try:
            return int(m.group(1))
        except Exception:
            pass
    return 0


# ---------------------------------------------------------------- 主类
class Spider(BaseSpider):
    NAME_ = NAME
    HOST_ = DEF_HOST

    def __init__(self):
        # T4：__init__ 只放静态状态，不发网络请求
        self.host = DEF_HOST
        self.extend = ''
        self.timeout = 20
        self._cache = {}
        self._det = {}

    # ------------------------------------------------------------ 生命周期
    def getName(self):
        return NAME

    def init(self, extend=''):
        host = ''
        try:
            if isinstance(extend, dict):
                host = _s(extend.get('host') or extend.get('site') or '')
            elif isinstance(extend, (list, tuple)):
                host = _s(extend[0]) if extend else ''
            else:
                s = _s(extend).strip()
                if s.startswith('{'):
                    try:
                        host = _s(json.loads(s).get('host') or '')
                    except Exception:
                        host = ''
                elif s.lower().startswith('http'):
                    host = s
        except Exception:
            host = ''
        host = _s(host).strip().strip('"').strip("'")
        if host and not re.match(r'^https?://', host, re.I):
            host = 'https://' + host
        self.host = host.rstrip('/') if host else DEF_HOST
        self.extend = _s(extend)
        return None

    def isVideoFormat(self, url):
        u = _s(url).lower()
        return bool(re.search(r'\.(m3u8|mp4|flv|mkv|ts)(\?|$)', u)) or 'm3u8' in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self._cache = {}
            self._det = {}
        except Exception:
            pass
        return None

    # ------------------------------------------------------------ 取页（带短缓存）
    def _headers(self):
        return {'User-Agent': UA, 'Referer': self.host + '/',
                'Accept-Language': 'zh-CN,zh;q=0.9'}

    def _url(self, path):
        p = _s(path)
        if re.match(r'^https?://', p, re.I):
            return p
        return self.host + (p if p.startswith('/') else '/' + p)

    def _get(self, path, ttl=20, retry=1):
        """取页面文本；命中缓存直接回，失败返回空串不抛异常（避免壳端空白）"""
        url = self._url(path)
        now = time.time()
        hit = self._cache.get(url)
        if hit and now - hit[0] < ttl:
            return hit[1]
        text = ''
        for _ in range(retry + 1):
            code, raw = _open(url, self._headers(), self.timeout)
            if code == 200 and raw:
                text = _text(raw)
                break
        if text:
            if len(self._cache) > 40:
                self._cache.clear()
            self._cache[url] = (now, text)
        return text

    # ------------------------------------------------------------ 首页
    def homeContent(self, filter=False):
        cards = _cards(self._get('/', ttl=60))
        return {'class': [{'type_id': t, 'type_name': n} for t, n in TV_CLASSES],
                'list': cards[:40],
                'filters': self._filters()}

    def homeVideoContent(self):
        return {'list': _cards(self._get('/', ttl=60))[:40]}

    def _filters(self):
        rows = [
            {'key': 'class', 'name': '类型',
             'value': [{'n': '全部', 'v': ''}] + [{'n': c, 'v': c} for c in CLASSES if c != '全部']},
            {'key': 'year', 'name': '年份',
             'value': [{'n': '全部', 'v': ''}] + [{'n': y, 'v': y} for y in YEARS if y != '全部']},
            {'key': 'by', 'name': '排序',
             'value': [{'n': '全部', 'v': ''}] + [{'n': n, 'v': v} for v, n in SORTS if v]},
        ]
        return {TYPE_ID: rows, 'rank': []}

    # ------------------------------------------------------------ 分类 / 热榜
    def _list_path(self, page, extend):
        path = '/index.php/vod/type/id/%s' % TYPE_ID
        cls = _ext_val(extend, 'class')
        year = _ext_val(extend, 'year')
        by = _ext_val(extend, 'by')
        if cls:
            path += '/class/' + _q(cls)
        if year:
            path += '/year/' + _q(year)
        if by:
            path += '/by/' + _q(by)
        path += '/page/%d.html' % page
        return path

    def categoryContent(self, tid='', pg='1', filter=False, extend=''):
        try:
            page = max(1, int(_s(pg) or 1))
        except Exception:
            page = 1
        tid = _s(tid).strip() or TYPE_ID

        if tid == 'rank':
            h = self._get('/index.php/label/rank.html', ttl=60) if page == 1 else ''
            cards = _cards(h)
            return {'list': cards, 'page': 1, 'pagecount': 1,
                    'limit': len(cards) or 30, 'total': len(cards)}

        h = self._get(self._list_path(page, extend))
        cards = _cards(h)
        return {'list': cards, 'page': page,
                'pagecount': _pagecount(h) if h else page,
                'limit': len(cards) or 24,
                'total': _total(h)}

    # ------------------------------------------------------------ 搜索
    def searchContent(self, key='', quick=False, pg='1'):
        try:
            page = max(1, int(_s(pg) or 1))
        except Exception:
            page = 1
        kw = _s(key).strip()
        if not kw:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 24, 'total': 0}

        h = self._get('/index.php/vod/search/page/%d/wd/%s.html' % (page, _q(kw)))
        cards = _cards(h)
        if not cards and page == 1:
            cards = self._suggest(kw)

        # 搜索页不给「共N部 / x/N页」，用满页信号放一页，壳才能继续往下翻
        pc = _pagecount(h)
        if pc <= 1 and len(cards) >= 24:
            pc = page + 1
        return {'list': cards, 'page': page,
                'pagecount': max(pc, page) if cards else page,
                'limit': len(cards) or 24,
                'total': _total(h)}

    def _suggest(self, kw):
        out = []
        try:
            txt = self._get('/index.php/ajax/suggest?mid=1&wd=%s' % _q(kw), ttl=5)
            data = json.loads(txt or '{}')
            for x in (data.get('list') or []):
                vid, name = _s(x.get('id')), _name(x.get('name'))
                if vid and name:
                    out.append({'vod_id': vid, 'vod_name': name,
                                'vod_pic': _abs(x.get('pic') or ''),
                                'vod_remarks': '', 'vod_content': ''})
        except Exception:
            out = []
        return out

    # ------------------------------------------------------------ 详情
    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        raw = ids[0] if isinstance(ids, (list, tuple)) else ids
        raw = _s(raw).strip().strip("'\"").split('|')[0]
        m = re.search(r'(\d{2,})', raw)
        vid = m.group(1) if m else ''
        if not vid:
            return {'list': []}
        vod = self._detail(vid)
        return {'list': [vod]} if vod else {'list': []}

    def _detail(self, vid):
        now = time.time()
        hit = self._det.get(vid)
        if hit and now - hit[0] < 300:
            return hit[1]

        h = self._get('/index.php/vod/detail/id/%s.html' % vid)
        if not h:
            return {'vod_id': vid, 'vod_name': '影片' + vid, 'vod_pic': '',
                    'vod_play_from': '', 'vod_play_url': ''}

        title = ''
        tm = re.search(r'<h1[^>]*>([\s\S]*?)</h1>', h, re.I)
        if tm:
            title = _name(tm.group(1))

        pic = ''
        om = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', h, re.I)
        if om:
            pic = _abs(om.group(1))
        if not pic:
            sec = re.search(r'<section[^>]*class="[^"]*detail[\s\S]{0,1500}', h, re.I)
            im = IMG_RE.search(sec.group(0) if sec else h)
            pic = _abs(im.group(1)) if im else ''

        content = ''
        cm = (re.search(r'简介[\s\S]{0,120}?</h2>([\s\S]*?)(?:</section>|</div>\s*</section>)', h, re.I)
              or re.search(r'简介[\s\S]{0,300}?(?:<p[^>]*>|<div[^>]*>)([\s\S]*?)</(?:p|div)>', h, re.I))
        if cm:
            content = _clean(cm.group(1))[:600]

        actor = ''
        am = re.search(r'主演[:：]\s*([^<]{1,80})', h)
        if am:
            actor = _clean(am.group(1))

        upd = ''
        um = re.search(r'更新[:：]\s*([\d-]{6,12})', h)
        if um:
            upd = um.group(1)

        # 选集：只留本片 id，按线路 sid 分组
        lines, order = {}, []
        for m in EP_ALL_RE.finditer(h):
            if m.group(1) != vid:
                continue
            sid, nid, name = m.group(2), m.group(3), _clean(m.group(4))
            if '立即播放' in name:
                continue
            if not name:
                name = ('第%02d集' % int(nid)) if nid.isdigit() else ('第' + nid + '集')
            if sid not in lines:
                lines[sid] = []
                order.append(sid)
            item = '$%s@/index.php/vod/play/id/%s/sid/%s/nid/%s.html' % (name, vid, sid, nid)
            if item not in lines[sid]:
                lines[sid].append(item)

        if not order:   # 详情页没列选集（单片），退回第一条播放链
            lines = {'1': ['$正片@/index.php/vod/play/id/%s/sid/1/nid/1.html' % vid]}
            order = ['1']

        eps_all = sum(len(lines[s]) for s in order)
        froms = [('线路' + s) if len(order) > 1 else '默认线路' for s in order]

        vod = {
            'vod_id': vid,
            'vod_name': title or ('影片' + vid),
            'vod_pic': pic,
            'vod_remarks': ('更新 ' + upd) if upd else (('全%d集' % eps_all) if eps_all > 1 else ''),
            'vod_year': upd[:4] if upd else '',
            'vod_area': '大陆',
            'vod_lang': '国语',
            'vod_actor': actor,
            'vod_director': '',
            'vod_content': content,
            'vod_play_from': '$$$'.join(froms),
            'vod_play_url': '$$$'.join('#'.join(lines[s]) for s in order),
        }
        if len(self._det) > 30:
            self._det.clear()
        self._det[vid] = (now, vod)
        return vod

    # ------------------------------------------------------------ 播放
    def playerContent(self, flag='', id='', vipFlags=''):
        raw = _s(id).strip()
        if '@' in raw:
            raw = raw.rsplit('@', 1)[-1].strip()
        if not raw:
            return {'parse': 0, 'url': '', 'header': {}}
        header = {'Referer': self.host + '/', 'User-Agent': UA}
        if self.isVideoFormat(raw):
            return {'parse': 0, 'url': raw, 'header': header}

        h = self._get(raw, ttl=300)
        cfg = {}
        pm = (re.search(r'player_aaaa\s*=\s*(\{[\s\S]*?\})\s*(?:<|;)', h)
              or re.search(r'player_aaaa\s*=\s*(\{[\s\S]*?\})', h))
        if pm:
            try:
                cfg = json.loads(pm.group(1))
            except Exception:
                cfg = {}

        url = _s(cfg.get('url')).replace('\\/', '/').strip()
        enc = _s(cfg.get('encrypt')) if cfg.get('encrypt') is not None else '0'
        try:
            if url and enc == '1':
                url = unquote(url)
            elif url and enc == '2':
                import base64
                url = unquote(base64.b64decode(url + '=' * (-len(url) % 4))
                              .decode('utf-8', 'ignore'))
        except Exception:
            pass

        if re.match(r'^https?://', url, re.I):
            return {'parse': 0, 'url': url, 'header': header}

        # 兜底：页面里直接出现的 m3u8/mp4
        mm = re.search(r'https?://[^"\'<>\s]+\.(?:m3u8|mp4)[^"\'<>\s]*', h, re.I)
        if mm:
            return {'parse': 0, 'url': mm.group(0).replace('\\/', '/'), 'header': header}

        return {'parse': 0, 'url': '', 'header': header}

    def liveContent(self, url=''):
        return ''

    def localProxy(self, param):
        return [404, 'text/plain', '']


# ---------------------------------------------------------------- 模块级转发（默影视必需）
_sp = None


def _ins():
    global _sp
    if _sp is None:
        _sp = Spider()
    return _sp


def getName():
    return _ins().getName()


def init(extend=''):
    return _ins().init(extend)


def homeContent(filter=False):
    return _ins().homeContent(filter)


def homeVideoContent():
    return _ins().homeVideoContent()


def categoryContent(tid='', pg='1', filter=False, extend=''):
    return _ins().categoryContent(tid, pg, filter, extend)


def detailContent(ids):
    return _ins().detailContent(ids)


def searchContent(key='', quick=False, pg='1'):
    return _ins().searchContent(key, quick, pg)


def playerContent(flag='', id='', vipFlags=''):
    return _ins().playerContent(flag, id, vipFlags)


def liveContent(url=''):
    return ''


def localProxy(param):
    return _ins().localProxy(param)


def isVideoFormat(url):
    return _ins().isVideoFormat(url)


def manualVideoCheck():
    return False


def destroy():
    return _ins().destroy()


# ---------------------------------------------------------------- 自检
if __name__ == '__main__':
    if '--selftest' in sys.argv:
        try:
            init('')
            print(getName())
            print('home:', len((homeContent(False) or {}).get('list') or []))
            print('cate:', len((categoryContent('20', '1', False, '') or {}).get('list') or []))
        except Exception:
            traceback.print_exc()
    else:
        print(NAME + ' 已加载：homeContent/categoryContent/detailContent/playerContent/searchContent')