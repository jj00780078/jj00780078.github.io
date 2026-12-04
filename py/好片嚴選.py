# coding: utf-8
"""
好片严选 haopianwang.com —— 影视仓 / TVBox 单文件源

站点的真实结构（2026-12 实测）：
    分类   /vodshow/<tid>[/area/<地区>][/year/<年份>][/by/<hits|score>][/page/<n>].html
    详情   /voddetail/<id>.html                 （选集在 hp-ep-btn 里，每条带 sid/nid）
    播放   /player/ec?episode=<id>-<sid>-<nid>  （HP_PLAYER_CONFIG 里给 m3u8）
    搜索   /vodsearch.html?wd=<关键词>&page=<n>

说明：
    - 无需登录、无需 cookie，站点自身也不校验 referer。
    - 播放地址是第三方 CDN 的 m3u8，各条线路存活情况随时变化，所以播放前会并发探活，
      挑第一个真能返回 #EXTM3U 的；全都不活时返回站点自己的 m3u8 代理地址兜底。
    - 其它状态码/空响应一律当死链跳过，不会把死链丢给播放器（那样就是转圈）。
"""

import base64
import gzip
import json
import re
import ssl
import time
import html as _html
from urllib.parse import quote, parse_qs, urlparse
from urllib.request import Request, urlopen

try:
    from base.spider import Spider as BaseSpider
except Exception:  # 命令行自测时没有宿主环境
    class BaseSpider(object):
        pass

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


class Spider(BaseSpider):
    host = "https://haopianwang.com"
    page_size = 36
    timeout = 15
    probe_timeout = 4

    _cache = {}
    _cache_ttl = 600
    _bad_host = {}
    _bad_ttl = 300

    classes = [
        {"type_id": "1", "type_name": "电影"},
        {"type_id": "2", "type_name": "剧集"},
        {"type_id": "3", "type_name": "综艺"},
        {"type_id": "4", "type_name": "动漫"},
        {"type_id": "5", "type_name": "短剧"},
        {"type_id": "6", "type_name": "纪录片"},
        {"type_id": "7", "type_name": "动作片"},
        {"type_id": "8", "type_name": "喜剧片"},
        {"type_id": "9", "type_name": "爱情片"},
        {"type_id": "10", "type_name": "科幻片"},
        {"type_id": "11", "type_name": "恐怖惊悚"},
        {"type_id": "12", "type_name": "剧情片"},
        {"type_id": "13", "type_name": "战争犯罪"},
        {"type_id": "14", "type_name": "奇幻冒险"},
        {"type_id": "15", "type_name": "大陆剧"},
        {"type_id": "16", "type_name": "港台剧"},
        {"type_id": "17", "type_name": "日韩剧"},
        {"type_id": "18", "type_name": "欧美剧"},
        {"type_id": "19", "type_name": "海外剧"},
        {"type_id": "20", "type_name": "大陆综艺"},
        {"type_id": "21", "type_name": "港台综艺"},
        {"type_id": "22", "type_name": "日韩综艺"},
        {"type_id": "23", "type_name": "欧美综艺"},
        {"type_id": "24", "type_name": "国产动漫"},
        {"type_id": "25", "type_name": "日本动漫"},
        {"type_id": "26", "type_name": "欧美动漫"},
    ]

    area_list = ["大陆", "香港", "台湾", "美国", "韩国", "日本", "英国",
                 "法国", "泰国", "印度", "其他"]
    year_list = [str(y) for y in range(2026, 1999, -1)]
    sort_list = [("", "最近更新"), ("hits", "人气最高"), ("score", "评分最高")]

    # ---------- 宿主接口 ----------
    def getName(self):
        return "好片严选"

    def getDependence(self):
        return []

    def setExtendInfo(self, extend):
        return None

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return ".m3u8" in u or ".mp4" in u or ".flv" in u

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return None

    def init(self, extend="", *args, **kwargs):
        try:
            cfg = {}
            if isinstance(extend, dict):
                cfg = extend
            elif isinstance(extend, str) and extend.strip().startswith("{"):
                cfg = json.loads(extend)
            base = str(cfg.get("base") or cfg.get("host") or "").strip().rstrip("/")
            if base.startswith("http"):
                self.host = base
            if cfg.get("page_size"):
                self.page_size = max(6, int(cfg.get("page_size") or 36))
            if cfg.get("timeout"):
                self.timeout = max(5, int(cfg.get("timeout") or 20))
        except Exception:
            pass
        return None

    # ---------- 网络 ----------
    def _fetch(self, url, timeout=None, referer=None, mobile=False):
        hdr = {
            "User-Agent": MOBILE_UA if mobile else UA,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "identity",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        if referer:
            hdr["Referer"] = referer
        try:
            req = Request(url, headers=hdr)
            with urlopen(req, timeout=timeout or self.timeout,
                         context=ssl.create_default_context()) as r:
                raw = r.read()
        except ssl.SSLError:
            req = Request(url, headers=hdr)
            with urlopen(req, timeout=timeout or self.timeout,
                         context=ssl._create_unverified_context()) as r:
                raw = r.read()
        if raw[:2] == b"\x1f\x8b":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        text = raw.decode("utf-8", "ignore").strip()
        # 站点有时把整页 HTML 当成 JSON 字符串返回（两侧多一层引号 + \uXXXX 转义），这里拆掉
        for _ in range(2):
            if text[:1] != '"':
                break
            try:
                text = json.loads(text)
            except Exception:
                break
        return text

    def _page(self, url, marker=None, tries=2, timeout=None):
        """抓页面；站点偶发 403/404/空响应，失败或没抓到关键结构就换 UA 再来一次"""
        last = ""
        for i in range(max(1, tries)):
            try:
                txt = self._fetch(url, timeout=timeout or self.timeout, mobile=bool(i % 2))
                if not marker or marker in txt:
                    return txt
                last = txt
            except Exception:
                continue
        return last

    @staticmethod
    def _text(s):
        s = re.sub(r"<[^>]+>", "", s or "")
        s = _html.unescape(s)
        return re.sub(r"\s+", " ", s).strip()

    @staticmethod
    def _clean(s):
        return (s or "").replace("$", " ").replace("#", " ").replace("|", " ").strip()

    # ---------- 列表解析 ----------
    def _cards(self, page):
        out, seen = [], set()
        for chunk in page.split('<div class="hp-card"')[1:]:
            m = re.search(r"/voddetail/(\d+)\.html", chunk)
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            name = ""
            tm = re.search(r'class="hp-card-title"[^>]*>(.*?)</div>', chunk, re.S)
            if tm:
                name = self._text(tm.group(1))
            if not name:
                tt = re.search(r'class="hp-card-poster"[^>]*title="([^"]*)"', chunk)
                name = self._text(tt.group(1)) if tt else ""
            if not name:
                continue
            pic = ""
            pm = re.search(r'data-fallback="([^"]+)"', chunk)
            if pm:
                pic = _html.unescape(pm.group(1)).strip()
            if not pic:
                sm = re.search(r'class="hp-card-img"[^>]*\bsrc="([^"]+)"', chunk, re.S)
                if sm:
                    pic = _html.unescape(sm.group(1)).strip()
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = self.host + pic
            remarks = ""
            rm = re.search(r'class="hp-card-badge-left"[^>]*>(.*?)</span>', chunk, re.S)
            if rm:
                remarks = self._text(rm.group(1))
            if not remarks:
                sm = re.search(r'class="hp-card-sub"[^>]*>(.*?)</div>', chunk, re.S)
                if sm:
                    remarks = self._text(sm.group(1))
            seen.add(vid)
            out.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return out

    @staticmethod
    def _pageinfo(page, pg=1):
        m = re.search(r"共\s*(\d+)\s*部影片\s*·\s*(?:当前)?第\s*(\d+)\s*/\s*(\d+)\s*页", page)
        if m:
            return int(m.group(1)), max(1, int(m.group(3)))
        return 0, pg

    # ---------- 首页 ----------
    def homeContent(self, filter=None, *args, **kwargs):
        filters = {}
        try:
            opts_area = [{"n": "全部", "v": ""}] + [{"n": a, "v": a} for a in self.area_list]
            opts_year = [{"n": "全部", "v": ""}] + [{"n": y, "v": y} for y in self.year_list]
            opts_sort = [{"n": n, "v": v} for v, n in self.sort_list]
            for c in self.classes:
                filters[c["type_id"]] = [
                    {"key": "area", "name": "地区", "value": opts_area},
                    {"key": "year", "name": "年份", "value": opts_year},
                    {"key": "by", "name": "排序", "value": opts_sort},
                ]
        except Exception:
            filters = {}
        return {"class": self.classes, "filters": filters}

    def homeVideoContent(self, *args, **kwargs):
        for url in (self.host + "/", self.host + "/vodshow/1.html"):
            try:
                page = self._page(url, "hp-card")
                items = self._cards(page)
                if items:
                    return {"list": items}
            except Exception:
                continue
        return {"list": []}

    # ---------- 分类 ----------
    def _cat_url(self, tid, pg, extend):
        parts = []
        if isinstance(extend, dict):
            area = str(extend.get("area") or "").strip()
            year = str(extend.get("year") or "").strip()
            by = str(extend.get("by") or "").strip()
            if area and area != "全部":
                parts.append("area/" + quote(area, safe=""))
            if year and year != "全部":
                parts.append("year/" + quote(year, safe=""))
            if by in ("hits", "score"):
                parts.append("by/" + by)
        url = self.host + "/vodshow/" + quote(str(tid), safe="")
        if parts:
            url += "/" + "/".join(parts)
        if pg > 1:
            url += "/page/%d" % pg
        return url + ".html"

    def categoryContent(self, tid=None, pg=1, filter=None, extend=None, *args, **kwargs):
        try:
            pg = max(1, int(pg or 1))
        except Exception:
            pg = 1
        if not tid and isinstance(pg, str):
            tid = pg
        tid = str(tid or "1").strip()
        # 有的宿主把参数塞在 args 里
        if isinstance(filter, dict) and not isinstance(extend, dict):
            extend = filter
        for extra in args:
            if isinstance(extra, dict) and not extend:
                extend = extra
        try:
            url = self._cat_url(tid, pg, extend)
            page = self._page(url, "hp-card")
            items = self._cards(page)
            total, pages = self._pageinfo(page, pg)
            if not items and pg > 1:
                pages = pg
            return {
                "list": items,
                "page": pg,
                "pagecount": pages,
                "limit": self.page_size,
                "total": total or len(items),
            }
        except Exception:
            return {"list": [], "page": pg, "pagecount": pg, "limit": self.page_size, "total": 0}

    # ---------- 详情 ----------
    def _ld(self, page):
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
        if not m:
            return {}
        try:
            data = json.loads(m.group(1))
        except Exception:
            return {}
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(nodes, list):
            nodes = [data]
        want = ("Movie", "TVSeries", "TVShow", "TVEpisode", "VideoObject", "CreativeWork")
        for node in nodes:
            if isinstance(node, dict) and str(node.get("@type")) in want:
                return node
        return {}

    @staticmethod
    def _people(node, key):
        val = node.get(key) or []
        names = []
        if isinstance(val, dict):
            val = [val]
        if isinstance(val, list):
            for x in val:
                if isinstance(x, dict):
                    n = str(x.get("name") or "").strip()
                    if n:
                        names.append(n)
                elif x:
                    names.append(str(x).strip())
        return ",".join(names)

    def detailContent(self, ids=None, *args, **kwargs):
        try:
            vid = ""
            if isinstance(ids, (list, tuple)) and ids:
                vid = str(ids[0])
            elif isinstance(ids, str):
                vid = ids
            m = re.search(r"(\d+)", vid or "")
            if not m:
                return {"list": []}
            vid = m.group(1)

            ck = "v:%s" % vid
            now = time.time()
            hit = self._cache.get(ck)
            if hit and now - hit[1] < 180:
                return {"list": [dict(hit[0])]}

            page = self._page(self.host + "/voddetail/%s.html" % vid, "hp-detail-title", tries=3)
            node = self._ld(page)

            name = ""
            tm = re.search(r'<h1 class="hp-detail-title"[^>]*>(.*?)</h1>', page, re.S)
            if tm:
                name = self._text(tm.group(1))
            if not name:
                name = str(node.get("name") or "").strip()
            if not name:
                return {"list": []}

            pic = ""
            pm = re.search(r'class="hp-detail-poster".*?data-fallback="([^"]+)"', page, re.S)
            if pm:
                pic = _html.unescape(pm.group(1)).strip()
            if not pic:
                pic = str(node.get("image") or "").strip()
            if pic.startswith("//"):
                pic = "https:" + pic

            year, area, type_name, remarks = "", "", "", ""
            tags_m = re.search(r'<div class="hp-detail-tags">(.*?)</div>', page, re.S)
            if tags_m:
                block = tags_m.group(1)
                for href, txt in re.findall(r'<a class="hp-detail-tag" href="([^"]+)"[^>]*>(.*?)</a>', block, re.S):
                    txt = self._text(txt)
                    if "/year/" in href:
                        year = year or txt
                    elif "/area/" in href:
                        area = area or txt
                    elif re.search(r"/vodshow/\d+\.html$", href):
                        type_name = type_name or txt
                spans = [self._text(x) for x in
                         re.findall(r'<span class="hp-detail-tag"[^>]*>(.*?)</span>', block, re.S)]
                spans = [x for x in spans if x]
                if spans:
                    remarks = spans[-1]
                    if not area and len(spans) >= 2:
                        area = spans[0]
            if not year:
                year = str(node.get("datePublished") or "").strip()[:4]
            if not type_name:
                genre = node.get("genre") or []
                if isinstance(genre, list) and genre:
                    type_name = str(genre[-1])

            director = self._people(node, "director")
            if not director:
                dm = re.search(r'<strong>\s*导演：\s*</strong>\s*<span[^>]*>(.*?)</span>', page, re.S)
                if dm:
                    director = self._text(dm.group(1))
            actor = self._people(node, "actor")
            if not actor:
                am = re.search(r'<strong>\s*主演：\s*</strong>\s*<span[^>]*>(.*?)</span>', page, re.S)
                if am:
                    actor = self._text(am.group(1))

            content = str(node.get("description") or "").strip()
            if not content:
                cm = re.search(r'<meta name="description" content="([^"]*)"', page)
                if cm:
                    content = _html.unescape(cm.group(1)).strip()

            # 线路名（顺序与选集分组一一对应）
            tabs = []
            for m2 in re.finditer(
                    r'<button[^>]*class="hp-source-tab[^"]*"[^>]*data-line-raw-name="([^"]*)"(.*?)</button>',
                    page, re.S):
                raw = self._text(m2.group(1))
                nm = re.search(r'<span data-line-name>([^<]*)</span>', m2.group(2))
                shown = self._text(nm.group(1)) if nm else ""
                tabs.append(shown or raw or ("线路%d" % (len(tabs) + 1)))

            froms, urls = [], []
            groups = page.split('<div class="hp-ep-group')[1:]
            for idx, chunk in enumerate(groups):
                chunk = chunk.split("</section>")[0]
                eps, seen = [], set()
                for v, sid, nid, ep in re.findall(
                        r'<a class="hp-ep-btn" href="/vodplay/(\d+)-(\d+)-(\d+)\.html"[^>]*>(.*?)</a>',
                        chunk, re.S):
                    ep = self._clean(self._text(ep)) or ("第%s集" % nid)
                    key = "%s-%s-%s" % (v, sid, nid)
                    if key in seen:
                        continue
                    seen.add(key)
                    eps.append("%s$%s" % (ep, key))
                if not eps:
                    continue
                name_line = tabs[idx] if idx < len(tabs) else ("线路%d" % (idx + 1))
                froms.append(self._clean(name_line) or ("线路%d" % (idx + 1)))
                urls.append("#".join(eps))

            if not froms:
                return {"list": []}

            if not remarks:
                bits = [x for x in (year, area) if x]
                remarks = "·".join(bits)

            vod = {
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "type_name": type_name,
                "vod_year": year,
                "vod_area": area,
                "vod_actor": actor,
                "vod_director": director,
                "vod_remarks": remarks,
                "vod_content": content,
                "vod_play_from": "$$$".join(froms),
                "vod_play_url": "$$$".join(urls),
            }
            self._cache[ck] = (vod, now)
            return {"list": [vod]}
        except Exception:
            return {"list": []}

    # ---------- 搜索 ----------
    def searchContent(self, key=None, quick=False, pg="1", *args, **kwargs):
        word = key if isinstance(key, str) else ""
        page_no = 1
        try:
            page_no = max(1, int(pg or 1))
        except Exception:
            page_no = 1
        if not word:
            for x in (pg, quick):
                if isinstance(x, str) and not x.isdigit():
                    word = x
                    break
        if not word:
            return {"list": [], "page": 1}
        try:
            url = self.host + "/vodsearch.html?wd=" + quote(str(word), safe="")
            if page_no > 1:
                url += "&page=%d" % page_no
            page = self._page(url, "hp-card")
            items = self._cards(page)
            total, pages = self._pageinfo(page, page_no)
            return {
                "list": items,
                "page": page_no,
                "pagecount": pages,
                "limit": self.page_size,
                "total": total or len(items),
            }
        except Exception:
            return {"list": [], "page": page_no, "pagecount": page_no, "total": 0}

    # ---------- 播放 ----------
    @staticmethod
    def _decode(u):
        try:
            b = (parse_qs(urlparse(u).query).get("u") or [""])[0]
            if not b:
                return ""
            b += "=" * (-len(b) % 4)
            out = base64.urlsafe_b64decode(b.encode()).decode("utf-8", "ignore").strip()
            return out if out.startswith("http") else ""
        except Exception:
            return ""

    def _alive(self, url):
        if not url.startswith("http"):
            return False
        host = urlparse(url).netloc
        bad = self._bad_host.get(host)
        if bad and bad > time.time():
            return False
        hdr = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Range": "bytes=0-512",
            "Accept": "*/*",
            "Accept-Encoding": "identity",
        }
        try:
            req = Request(url, headers=hdr)
            try:
                r = urlopen(req, timeout=self.probe_timeout, context=ssl.create_default_context())
            except ssl.SSLError:
                r = urlopen(req, timeout=self.probe_timeout,
                            context=ssl._create_unverified_context())
            with r:
                code = getattr(r, "status", None) or r.getcode()
                if code not in (200, 206):
                    return False
                head = r.read(600)
            if not head:
                return False
            if head.lstrip().startswith(b"<"):
                if host != urlparse(self.host).netloc:
                    self._bad_host[host] = time.time() + self._bad_ttl
                return False
            if url.split("?")[0].lower().endswith(".m3u8") and b"#EXTM3U" not in head[:600]:
                if host != urlparse(self.host).netloc:
                    self._bad_host[host] = time.time() + self._bad_ttl
                return False
            return True
        except Exception:
            if host != urlparse(self.host).netloc:
                self._bad_host[host] = time.time() + self._bad_ttl
            return False

    def _pick(self, urls):
        """并发探活，谁先回真清单就用谁（同一集的不同 CDN 镜像，哪条都行）"""
        urls = list(dict.fromkeys([u for u in urls if u]))[:8]
        if not urls:
            return ""
        if len(urls) == 1:
            return urls[0] if self._alive(urls[0]) else ""
        try:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            ex = ThreadPoolExecutor(max_workers=len(urls))
            futs = {ex.submit(self._alive, u): u for u in urls}
            try:
                for f in as_completed(futs, timeout=self.probe_timeout + 1):
                    try:
                        if f.result():
                            ex.shutdown(wait=False)
                            return futs[f]
                    except Exception:
                        continue
            except Exception:
                pass
            ex.shutdown(wait=False)
            return ""
        except Exception:
            for u in urls:
                if self._alive(u):
                    return u
        return ""

    def _config(self, key):
        try:
            page = self._fetch(self.host + "/Player/ec?episode=" + key, timeout=12,
                               referer=self.host + "/vodplay/%s.html" % key, mobile=True)
        except Exception:
            return {}
        m = re.search(r"HP_PLAYER_CONFIG\s*=\s*(\{.*?\})\s*;\s*</script>", page, re.S)
        if not m:
            return {}
        try:
            return json.loads(m.group(1))
        except Exception:
            return {}

    def _other_eps(self, vid, sid, nid):
        """同一集的其它线路（某条线路这集挂了就换一条）"""
        try:
            nid_i = int(nid)
        except Exception:
            nid_i = 0
        sid_s = str(sid)
        ck = "d:%s" % vid
        now = time.time()
        hit = self._cache.get(ck)
        if hit and now - hit[1] < 600:
            data = hit[0]
        else:
            try:
                data = (self.detailContent([vid])["list"] or [{}])[0].get("vod_play_url") or ""
            except Exception:
                data = ""
            self._cache[ck] = (data, now)
        same_nid, same_pos = [], []
        if not data:
            return same_nid
        for line in data.split("$$$"):
            for i, item in enumerate(line.split("#")):
                if "$" not in item:
                    continue
                k = item.rsplit("$", 1)[-1].strip()
                if not k or k.startswith("%s-%s-" % (vid, sid_s)):
                    continue
                if nid_i and k.endswith("-%d" % nid_i):
                    same_nid.append(k)
                elif i == nid_i - 1:
                    same_pos.append(k)
        return same_nid + same_pos

    def playerContent(self, flag=None, id=None, vipFlags=None, *args, **kwargs):
        header = {"User-Agent": UA, "Referer": self.host + "/"}
        pid = str(id or "").strip()
        if "|" in pid:
            pid = pid.split("|", 1)[1].strip()
        m = re.search(r"(\d+)-(\d+)-(\d+)", pid)
        if not m:
            return {"parse": 1, "url": "", "header": header}
        key = "%s-%s-%s" % m.groups()

        now = time.time()
        cached = self._cache.get(key)
        if cached and now - cached[1] < self._cache_ttl:
            return {"parse": 0, "url": cached[0], "header": header}

        vid, sid, nid = m.groups()
        try:
            cfg = self._config(key)
        except Exception:
            cfg = {}
        if not cfg:
            try:
                alts = self._other_eps(vid, sid, nid)[:3]
            except Exception:
                alts = []
            for alt in alts:
                try:
                    cfg = self._config(alt)
                except Exception:
                    cfg = {}
                if cfg:
                    break
        if not cfg:
            return {"parse": 1, "url": "", "header": header}

        raw = []
        for u in [cfg.get("url") or ""] + list(cfg.get("backupUrls") or []):
            if not isinstance(u, str):
                continue
            u = u.strip()
            if not u:
                continue
            if u.startswith("//"):
                u = "https:" + u
            elif u.startswith("/"):
                u = self.host + u
            if u not in raw:
                raw.append(u)

        direct, proxy = [], []
        for u in raw:
            real = self._decode(u)
            if real and real not in direct:
                direct.append(real)
            if "api_hp.php" in u and u not in proxy:
                proxy.append(u)

        if cfg.get("forceProxy"):
            hit = self._pick(proxy) or self._pick(direct)
        else:
            mixed = []
            for i in range(max(len(direct), len(proxy))):
                if i < len(direct):
                    mixed.append(direct[i])
                if i < len(proxy):
                    mixed.append(proxy[i])
            hit = self._pick(mixed[:8]) or self._pick(mixed)

        if not hit:
            hit = proxy[0] if proxy else (direct[0] if direct else "")
        if not hit:
            return {"parse": 1, "url": "", "header": header}

        self._cache[key] = (hit, now)
        return {"parse": 0, "url": hit, "header": header}


if __name__ == "__main__":
    import sys

    s = Spider()
    s.init()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "home"
    if cmd == "home":
        print(json.dumps(s.homeContent(True)["class"][:3], ensure_ascii=False))
        print(json.dumps(s.homeVideoContent()["list"][:2], ensure_ascii=False, indent=1))
    elif cmd == "cat":
        tid = sys.argv[2] if len(sys.argv) > 2 else "1"
        pg = sys.argv[3] if len(sys.argv) > 3 else "1"
        r = s.categoryContent(tid, pg, True, {})
        print("total=%s pages=%s n=%s" % (r["total"], r["pagecount"], len(r["list"])))
        print(json.dumps(r["list"][:3], ensure_ascii=False, indent=1))
    elif cmd == "search":
        r = s.searchContent(sys.argv[2], False, "1")
        print("total=%s pages=%s n=%s" % (r.get("total"), r.get("pagecount"), len(r["list"])))
        print(json.dumps(r["list"][:3], ensure_ascii=False, indent=1))
    elif cmd == "detail":
        r = s.detailContent([sys.argv[2]])
        v = r["list"][0] if r["list"] else {}
        print(v.get("vod_name"), "|", v.get("vod_remarks"), "|", v.get("vod_year"), v.get("vod_area"))
        print("线路:", v.get("vod_play_from"))
        print("首条:", (v.get("vod_play_url") or "").split("#")[0][:120])
    elif cmd == "play":
        print(json.dumps(s.playerContent("", sys.argv[2]), ensure_ascii=False))
