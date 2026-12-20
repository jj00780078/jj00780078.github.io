# coding: utf-8
# 51K-看片官网 .py 站源 (TVBox / FongMi) —— 纯标准库, HTML 解析
# ============================================================
# 联调状态 (2026-12-13, 沙盒真实网络实测):
# - https://a1.by006.xyz/ 沙盒直连 200 无 Cloudflare 挑战,
#   六方法已真实网络实测 (见交付报告条数)。
# - 采集 API /api.php/provide/vod/ 返回 closed, 不可用,
#   走 HTML 解析。MacCMS 形态但无 /voddetail 详情页:
#   列表卡片直达播放页 /vodplay/<id>-<sid>-<nid>.html。
# - host 轮换以 a1.by006.xyz 打头; 这类站域名常换, ext 可传
#   {"host": "https://新域名"} 覆盖首选 host, 命中记住。
#
# 站点结构 (2026-12-13 实测):
# - 分类 /vodtype/<id>-<页>.html, 每页 10 条 (+广告卡外站
#   链接跳过), 分页器标总页数 (如精选 /1693)。分类 21 个:
#   1 精选 2 极品 3 日韩 4 特供 5 伪娘天菜 6 主播直播
#   7 学生空姐 8 探花优选 9 国产私拍 10 中文字幕 11 SM反差
#   12 男同鲜肉 13 撸管必看 14 偷情乱伦 15 玩转户外
#   16 传媒出品 20 黑料吃瓜 21 AV解说 22 肌肉猛男
#   23 主奴调教 24 颜值明星 25 高清无码
#   (站内导航名带 ❤/🔒 装饰, class 里已去掉。)
# - 卡片: a[href=/vodplay/<id>-1-1.html] 包 img(data-src 封面,
#   alt=标题) + pre-time 时长 + pre-hits 观看数 + rank-title
#   标题。封面 pp*.xbp*.top/upload/vod/...jpg, 实测 200 JPEG。
# - 搜索 /vodsearch/<关键词>----------<页>---.html (实测出片)。
# - /label/live.html 是 JS iframe 嵌入直播, 无直链流, 不做
#   直播分类 (分类 6 主播直播是普通点播分类, 照常收)。
#
# 播放:
# - 播放页 var player_aaaa={...,"encrypt":0,"url":"https:\/\/
#   <cdn>\/...\/index.m3u8","from":"s8m3u8","sid":1,"nid":1}
#   encrypt=0 直链 m3u8 (主清单->子清单, AES METHOD=NONE,
#   实测清单/分片可拉), parse:0 + header{UA,Referer=播放页}。
#   encrypt=1 按 MacCMS 约定 unquote、=2 base64 后 unquote
#   (本站实测为 0, 1/2 为通用兜底未实测)。探活确认 HTML
#   错误页才退 parse:1 播放页, 绝不假直链。单线「直连」,
#   详情页若出现同 id 多 sid/nid 链接则按线路/集数展开。
#
# 配置示例:
#   {"key": "by006", "name": "51K-看片官网", "type": 3,
#    "api": "by006.py", "searchable": 1, "quickSearch": 1,
#    "filterable": 1, "changeable": 1}
#   可选 "ext": {"host": "https://新域名"}
import base64
import gzip
import html as _html
import json
import re
import ssl
import urllib.parse
import urllib.request
import zlib as _zl
from urllib.parse import quote, unquote, urljoin

from base.spider import Spider

DEFAULT_HOST = "https://a1.by006.xyz"
DEFAULT_HOSTS = ["https://a1.by006.xyz"]
DEFAULT_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")
DESKTOP_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PER_PAGE = 10

CLASSES = [
    ("1", "精选"), ("2", "极品"), ("3", "日韩"), ("4", "特供"),
    ("5", "伪娘天菜"), ("6", "主播直播"), ("7", "学生空姐"),
    ("8", "探花优选"), ("9", "国产私拍"), ("10", "中文字幕"),
    ("11", "SM反差"), ("12", "男同鲜肉"), ("13", "撸管必看"),
    ("14", "偷情乱伦"), ("15", "玩转户外"), ("16", "传媒出品"),
    ("20", "黑料吃瓜"), ("21", "AV解说"), ("22", "肌肉猛男"),
    ("23", "主奴调教"), ("24", "颜值明星"), ("25", "高清无码"),
]


class Spider(Spider):

    # ---------- 生命周期 ----------
    def getName(self):
        return "51K-看片官网"

    def getDependence(self):
        return []

    def _ensure(self):
        if not getattr(self, "host", ""):
            self.host = DEFAULT_HOST
        if not getattr(self, "hosts", None):
            self.hosts = list(DEFAULT_HOSTS)
        if not getattr(self, "ua", ""):
            self.ua = DEFAULT_UA
            self._custom_ua = False
        if not hasattr(self, "_custom_ua"):
            self._custom_ua = self.ua != DEFAULT_UA
        if not hasattr(self, "_cookie"):
            self._cookie = ""
        if not isinstance(getattr(self, "headers", None), dict):
            self.headers = {}

    def _browser_headers(self, ua=None, referer=None):
        self._ensure()
        ua = ua or self.ua
        referer = referer if referer is not None else self.host + "/"
        headers = {
            "User-Agent": ua,
            "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,"
                       "image/avif,image/webp,image/apng,*/*;q=0.8"),
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Cache-Control": "max-age=0",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin" if referer else "none",
            "Sec-Fetch-User": "?1",
        }
        if referer:
            headers["Referer"] = referer
        if not getattr(self, "_custom_ua", False) or ua != self.ua:
            mobile = "?1" if ua == DEFAULT_UA else "?0"
            platform = '"Android"' if ua == DEFAULT_UA else '"Windows"'
            if ua in (DEFAULT_UA, DESKTOP_UA):
                headers.update({
                    "Sec-CH-UA": ('"Google Chrome";v="131", "Chromium";v="131", '
                                  '"Not_A Brand";v="24"'),
                    "Sec-CH-UA-Mobile": mobile,
                    "Sec-CH-UA-Platform": platform,
                })
        if getattr(self, "_cookie", ""):
            headers["Cookie"] = self._cookie
        return headers

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self.hosts = list(DEFAULT_HOSTS)
        self.ua = DEFAULT_UA
        self._custom_ua = False
        self._cookie = ""
        self.headers = {}
        try:
            ext = extend
            if isinstance(ext, str) and ext.strip().startswith("{"):
                ext = json.loads(ext)
            if isinstance(ext, dict):
                host = str(ext.get("host") or "").strip().rstrip("/")
                if host:
                    if not host.startswith(("http://", "https://")):
                        host = "https://" + host
                    self.host = host
                    self.hosts = [host] + [h for h in DEFAULT_HOSTS
                                            if h != host]
                ua = str(ext.get("ua") or ext.get("UA") or "").strip()
                if ua:
                    self.ua = ua
                    self._custom_ua = True
                cookie = str(ext.get("cookie") or "").strip()
                if cookie:
                    self._cookie = cookie
        except Exception:
            pass
        self.headers = self._browser_headers()
        return None

    def setExtendInfo(self, extend=""):
        # 部分壳先调 setExtendInfo 再调 init(""), init 不清已注入值:
        # 这里把 ext 暂存, init 空参时恢复 (init 里 ext 为空不覆盖
        # 已有 host/ua/cookie 的实现见 _ensure 兜底 + 下方合并)。
        try:
            keep_host = getattr(self, "host", "")
            keep_ua = getattr(self, "ua", "")
            keep_cookie = getattr(self, "_cookie", "")
            self.init(extend)
            if not extend:
                if keep_host:
                    self.host = keep_host
                if keep_ua:
                    self.ua = keep_ua
                if keep_cookie:
                    self._cookie = keep_cookie
        except Exception:
            pass
        return None

    # ---------- 编码自适应解码 (参考 javrate.py) ----------
    @classmethod
    def _decode_score(cls, text):
        if not text:
            return -10 ** 9
        bad = text.count("\ufffd")
        pua = sum(1 for ch in text if "\ue000" <= ch <= "\uf8ff")
        c1 = sum(1 for ch in text if "\x80" <= ch <= "\x9f")
        cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
        return cjk * 2 - bad * 50 - pua * 20 - c1 * 20

    @classmethod
    def _decode_bytes(cls, raw, content_type=""):
        if not raw:
            return ""
        if isinstance(raw, str):
            return raw
        candidates = []
        m = re.search(r"charset=([\w-]+)", content_type or "", re.I)
        if m:
            candidates.append(m.group(1).lower())
        head = raw[:4096].decode("latin1", "ignore")
        m = re.search(r"charset=[\"']?([\w-]+)", head, re.I)
        if m:
            candidates.append(m.group(1).lower())
        candidates += ["utf-8", "big5", "gb18030"]
        alias = {"gb2312": "gb18030", "gbk": "gb18030",
                 "big5-hkscs": "big5", "utf8": "utf-8"}
        best, best_score = "", -10 ** 18
        seen = set()
        for enc in candidates:
            enc = alias.get(enc, enc)
            if enc in seen:
                continue
            seen.add(enc)
            try:
                text = raw.decode(enc)
                strict = True
            except Exception:
                text = raw.decode(enc, "ignore")
                strict = False
            score = cls._decode_score(text)
            if enc == "utf-8" and strict:
                score += 1000  # UTF-8 严格成功先验, 防短串被 gb18030 反超
            if score > best_score:
                best, best_score = text, score
        return best

    # ---------- 取数 ----------
    def _log(self, msg):
        try:
            self.log(msg)
        except Exception:
            pass

    @staticmethod
    def _is_blocked(txt):
        if not txt:
            return False
        return ("Just a moment" in txt or "cf-chl" in txt
                or "challenges.cloudflare.com" in txt
                or "Enable JavaScript and cookies" in txt
                or "Attention Required" in txt)

    def _fetch_urllib(self, url, hdr, timeout=12, retries=3):
        hdr2 = dict(hdr)
        hdr2.setdefault("Accept-Encoding", "gzip, deflate")
        # 本站 chunked 响应易截断 (沙盒实测): close + Range 明显改善,
        # 多次重试保留最长的一份, 拿到完整 </html> 即停。
        hdr2["Connection"] = "close"
        hdr2.setdefault("Range", "bytes=0-")
        best = ""
        for _ in range(max(1, int(retries))):
            try:
                req = urllib.request.Request(url, headers=hdr2)
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                with urllib.request.urlopen(req, timeout=timeout,
                                            context=ctx) as resp:
                    enc = ""
                    ctype = ""
                    try:
                        enc = (resp.info().get("Content-Encoding")
                               or "").lower()
                        ctype = resp.info().get("Content-Type") or ""
                    except Exception:
                        pass
                    try:
                        raw = resp.read()
                    except Exception as e:
                        # 服务端 chunked 截断时用已读到的 partial
                        raw = getattr(e, "partial", b"") or b""
                        if len(raw) < 1000:
                            raise
                    if "gzip" in enc:
                        try:
                            raw = gzip.decompress(raw)
                        except Exception:
                            try:
                                d = _zl.decompressobj(16 + _zl.MAX_WBITS)
                                raw = d.decompress(raw) + d.flush()
                            except Exception:
                                pass
                    elif "deflate" in enc:
                        try:
                            raw = _zl.decompress(raw)
                        except Exception:
                            try:
                                d = _zl.decompressobj(-_zl.MAX_WBITS)
                                raw = d.decompress(raw) + d.flush()
                            except Exception:
                                pass
                    text = self._decode_bytes(raw, ctype)
                    if len(text) > len(best):
                        best = text
                    if "</html>" in best[-200:].lower() or \
                            len(best) > 60000:
                        return best
            except Exception as e:
                self._log({"action": "URLLIB_FAIL", "url": url[:100],
                           "err": str(e)[:80]})
        return best

    def _fetch_text(self, url, headers=None, timeout=12, retries=2):
        self._ensure()
        hdr = dict(headers or self._browser_headers())
        txt = ""
        try:
            r = self.fetch(url, headers=hdr, timeout=timeout)
            if r is None:
                txt = ""
            elif isinstance(r, str):
                txt = r
            else:
                content = getattr(r, "content", None)
                if content:
                    ctype = ""
                    try:
                        ctype = (r.headers.get("Content-Type")
                                 or r.headers.get("content-type") or "")
                    except Exception:
                        pass
                    txt = self._decode_bytes(content, ctype)
                if not txt:
                    txt = getattr(r, "text", "") or ""
        except Exception as e:
            self._log({"action": "FETCH_FAIL", "url": url[:100],
                       "err": str(e)[:80]})
            txt = ""
        if (not txt) or self._is_blocked(txt) or \
                "</html>" not in txt[-200:].lower():
            u = self._fetch_urllib(url, hdr, timeout=timeout,
                                   retries=retries)
            if u and not self._is_blocked(u) and len(u) > len(txt):
                return u
            if txt and not self._is_blocked(txt):
                return txt
            return u if u and not self._is_blocked(u) else ""
        return txt

    def _get(self, url, headers=None, timeout=12, retries=2):
        """取数 + host 轮换: 当前 host 失败/被拦换其它 host 重试。"""
        self._ensure()
        txt = self._fetch_text(url, headers=headers, timeout=timeout,
                               retries=retries)
        if txt:
            return txt
        for host in list(getattr(self, "hosts", []) or []):
            if host in url:
                continue
            alt = re.sub(r"https?://[^/]+", host, url, count=1)
            if alt == url:
                continue
            txt = self._fetch_text(alt, headers=headers, timeout=timeout,
                                   retries=retries)
            if txt:
                self.host = host
                return txt
        return ""

    # ---------- 工具 ----------
    def fixUrl(self, url):
        self._ensure()
        if not url:
            return ""
        url = _html.unescape(str(url).strip())
        if url.startswith(("http://", "https://")):
            return url
        if url.startswith("//"):
            return "https:" + url
        return urljoin(self.host + "/", url.lstrip("/"))

    @staticmethod
    def cleanText(s):
        if s is None:
            return ""
        return re.sub(r"\s+", " ", _html.unescape(
            re.sub(r"<[^>]+>", " ", str(s)))).strip()

    @staticmethod
    def _pack_id(vid, name="", pic="", remarks=""):
        raw = json.dumps({"i": str(vid), "n": name or "", "p": pic or "",
                          "r": remarks or ""}, ensure_ascii=False)
        return "by:" + base64.urlsafe_b64encode(
            raw.encode("utf-8")).decode("ascii").rstrip("=")

    @staticmethod
    def _unpack_id(vid):
        vid = str(vid or "").strip()
        if vid.startswith("by:"):
            try:
                s = vid[3:]
                s += "=" * (-len(s) % 4)
                obj = json.loads(base64.urlsafe_b64decode(
                    s.encode("ascii")).decode("utf-8"))
                if isinstance(obj, dict) and obj.get("i"):
                    return obj
            except Exception:
                pass
        m = re.search(r"(\d+)", vid)
        return {"i": m.group(1) if m else "", "n": "", "p": "", "r": ""}

    # ---------- 列表解析 ----------
    def parseList(self, page_html):
        items = []
        seen = set()
        if not page_html:
            return items
        # 以 vod-item 卡片块切分; 广告卡 href 非 /vodplay/ 自动跳过
        blocks = re.split(r'class="vod-item[ "]', page_html)[1:]
        if not blocks:
            blocks = [page_html]
        for block in blocks:
            m = re.search(r'href="(/vodplay/(\d+)-\d+-\d+\.html)"', block)
            if not m:
                continue
            vid = m.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            pic = ""
            im = re.search(r'<img[^>]+data-src="([^"]+)"', block)
            if not im:
                im = re.search(r'<img[^>]+src="(https?://[^"]+)"', block)
            if im:
                pic = self.fixUrl(im.group(1))
            name = ""
            tm = re.search(r'class="rank-title"[^>]*>(.*?)</div>',
                           block, re.S)
            if tm:
                name = self.cleanText(tm.group(1))
            if not name:
                am = re.search(r'<img[^>]+alt="([^"]*)"', block)
                if am:
                    name = self.cleanText(am.group(1))
            if not name:
                name = vid
            remarks = ""
            dm = re.search(r'class="pre-time"[^>]*>\s*<span>([^<]+)</span>',
                           block)
            if dm:
                remarks = dm.group(1).strip()
            items.append({
                "vod_id": self._pack_id(vid, name, pic, remarks),
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    @staticmethod
    def _page_count(page_html, items, pg):
        if page_html:
            m = re.search(r"/\s*(\d{1,6})\s*</span>", page_html)
            if m:
                total = int(m.group(1))
                if total >= pg:
                    return total
            nums = [int(n) for n in re.findall(
                r"/vod(?:type|search)/[^\"']*?-(\d{1,6})\.html", page_html)]
            nums = [n for n in nums if 0 < n < 100000]
            if nums and max(nums) >= pg:
                return max(nums)
        if items and len(items) >= PER_PAGE:
            return pg + 1
        return pg

    # ---------- 六方法 ----------
    def homeContent(self, filter):
        self._ensure()
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in CLASSES]
        return {"class": classes,
                "filters": {tid: [] for tid, _ in CLASSES}}

    def homeVideoContent(self):
        self._ensure()
        try:
            page_html = self._get(self.host + "/")
            items = self.parseList(page_html)
            if items:
                return {"list": items[:30]}
            return {"list": self.categoryContent(
                "1", "1", True, {}).get("list", [])}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        self._ensure()
        try:
            pg = max(1, int(pg or 1))
        except Exception:
            pg = 1
        tid = str(tid or "1")
        if tid not in dict(CLASSES):
            tid = "1"
        try:
            url = "%s/vodtype/%s-%d.html" % (self.host, tid, pg)
            page_html = self._get(url)
            items = self.parseList(page_html)
            pagecount = self._page_count(page_html, items, pg)
            return {"list": items, "page": pg, "pagecount": pagecount,
                    "limit": PER_PAGE, "total": pagecount * PER_PAGE}
        except Exception:
            return {"list": [], "page": pg, "pagecount": pg,
                    "limit": PER_PAGE, "total": 0}

    def _play_page(self, vid, sid=1, nid=1):
        return "%s/vodplay/%s-%s-%s.html" % (self.host, vid, sid, nid)

    @staticmethod
    def _player_config(page_html):
        if not page_html:
            return {}
        m = re.search(r"var\s+player_aaaa\s*=\s*(\{.*?\})\s*</script>",
                      page_html, re.S)
        if not m:
            m = re.search(r"player_aaaa\s*=\s*(\{[^\n]*\})", page_html)
        if not m:
            return {}
        try:
            obj = json.loads(m.group(1))
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    def detailContent(self, ids):
        self._ensure()
        try:
            vid_raw = str(ids[0] if isinstance(ids, (list, tuple))
                          else ids or "")
            packed = self._unpack_id(vid_raw)
            vid = packed.get("i") or ""
            if not vid:
                return {"list": []}
            play_url = self._play_page(vid)
            page_html = self._get(play_url)
            name = packed.get("n") or ""
            pic = packed.get("p") or ""
            if page_html:
                tm = re.search(r"正在播放《(.+?)》", page_html)
                if tm and not name:
                    name = self.cleanText(tm.group(1))
                if not pic:
                    im = re.search(
                        r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"',
                        page_html)
                    if im:
                        pic = self.fixUrl(im.group(1))
            if not name:
                name = vid
            # 线路/集数: 扫描同 id 的 /vodplay/<id>-<sid>-<nid>.html
            lines = {}
            if page_html:
                for sid, nid in re.findall(
                        r"/vodplay/%s-(\d+)-(\d+)\.html" % re.escape(vid),
                        page_html):
                    lines.setdefault(int(sid), set()).add(int(nid))
            if not lines:
                lines = {1: {1}}
            play_from = []
            play_url_parts = []
            for idx, sid in enumerate(sorted(lines)):
                play_from.append("直连" if idx == 0 else "线路%d" % sid)
                eps = []
                for nid in sorted(lines[sid]):
                    eps.append("第%d集$%s-%d-%d" % (nid, vid, sid, nid))
                play_url_parts.append("#".join(eps))
            return {"list": [{
                "vod_id": vid_raw,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": packed.get("r") or "",
                "vod_play_from": "$$$".join(play_from),
                "vod_play_url": "$$$".join(play_url_parts),
            }]}
        except Exception:
            return {"list": []}

    def searchContent(self, key, quick, pg="1"):
        self._ensure()
        try:
            pg = max(1, int(pg or 1))
        except Exception:
            pg = 1
        key = str(key or "").strip()
        if not key:
            return {"list": [], "page": pg}
        try:
            url = "%s/vodsearch/%s----------%d---.html" % (
                self.host, quote(key), pg)
            page_html = self._get(url)
            items = self.parseList(page_html)
            pagecount = self._page_count(page_html, items, pg)
            return {"list": items, "page": pg, "pagecount": pagecount,
                    "limit": PER_PAGE, "total": pagecount * PER_PAGE}
        except Exception:
            return {"list": [], "page": pg}

    def _probe_media(self, url, headers):
        """真直链门禁: Range 拉首字节验 #EXTM3U/ftyp。
        确认 HTML 错误页返回 False; 网络异常不误杀返回 True。"""
        try:
            hdr = dict(headers)
            hdr["Range"] = "bytes=0-1023"
            req = urllib.request.Request(url, headers=hdr)
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with urllib.request.urlopen(req, timeout=10,
                                        context=ctx) as resp:
                head = resp.read(1024)
                ctype = (resp.info().get("Content-Type") or "").lower()
            if b"#EXTM3U" in head or b"ftyp" in head[:16]:
                return True
            if "text/html" in ctype or head.lstrip()[:1] == b"<":
                return False
            return True
        except Exception:
            return True

    @staticmethod
    def _decode_play_url(url, encrypt):
        url = _html.unescape(str(url or "")).replace("\\/", "/")
        try:
            enc = int(encrypt or 0)
        except Exception:
            enc = 0
        if enc == 1:
            url = unquote(url)
        elif enc == 2:
            try:
                url = unquote(base64.b64decode(url).decode("utf-8",
                                                            "ignore"))
            except Exception:
                pass
        return url.strip()

    def playerContent(self, flag, id, vipFlags):
        self._ensure()
        play_id = str(id or "").strip()
        m = re.match(r"^(\d+)-(\d+)-(\d+)$", play_id)
        if m:
            vid, sid, nid = m.group(1), m.group(2), m.group(3)
        else:
            packed = self._unpack_id(play_id)
            vid, sid, nid = packed.get("i") or "", "1", "1"
        play_page = self._play_page(vid, sid, nid) if vid else self.host
        header = {"User-Agent": self.ua, "Referer": play_page}
        try:
            page_html = self._get(play_page)
            cfg = self._player_config(page_html)
            url = self._decode_play_url(cfg.get("url"),
                                        cfg.get("encrypt"))
            if url.startswith(("http://", "https://")) and \
                    self._probe_media(url, header):
                return {"parse": 0, "url": url, "header": header}
        except Exception:
            pass
        return {"parse": 1, "url": play_page, "header": header}
